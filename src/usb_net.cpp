#include "usb_net.h"

#if defined(ARDUINO_RASPBERRY_PI_PICO_2W)

#include <Arduino.h>
#include <CoreMutex.h>
#include <LwipEthernet.h>
#include <USB.h>
#include <hardware/sync.h>
#include <lwip/etharp.h>
#include <lwip/init.h>
#include <lwip/timeouts.h>
#include <lwip/udp.h>
#include <lwip_wrap.h>  // LWIPMutex
#include <netif/ethernet.h>
#include <pico/unique_id.h>
#include <tusb-ncm.h>  // makes PlatformIO build TinyUSB's NCM driver
#include <tusb.h>
#include <class/net/ncm.h>
#include "dhcp_reply.h"

// Two locks: lwIP's and the core's USB.mutex. No code here takes one while it holds the
// other, so they cannot block each other.

namespace {

constexpr uint8_t kBoardIp[4] = {192, 168, 242, 1};
constexpr uint8_t kHostIp[4] = {192, 168, 242, 2};
constexpr uint32_t kOutFrames = 8;  // more than web_link.cpp has under way (kMaxQueuedAll)

struct Frame {
    volatile uint16_t len = 0;
    uint8_t data[CFG_TUD_NET_MTU];
};
Frame g_in;               // from the computer; free while len is 0
Frame g_out[kOutFrames];  // to the computer: a ring. linkOutput() moves the head, service() the tail.
volatile uint32_t g_outHead = 0, g_outTail = 0;
netif g_netif;
uint8_t g_mac[6];    // of the board
char g_hostMac[13];  // of the computer's side, as USB text
uint8_t g_epNotify, g_epOut, g_epIn, g_strName, g_strMac;

// Called by lwIP with its lock held, also from its background work.
err_t linkOutput(netif *, pbuf *p) {
    if (g_outHead - g_outTail == kOutFrames || p->tot_len > sizeof(Frame::data)) {
        return ERR_MEM;
    }
    Frame &f = g_out[g_outHead % kOutFrames];
    f.len = pbuf_copy_partial(p, f.data, p->tot_len, 0);
    __compiler_memory_barrier();
    g_outHead = g_outHead + 1;
    return ERR_OK;
}

err_t netifInit(netif *n) {
    n->name[0] = 'u';
    n->name[1] = 's';
    n->mtu = 1500;
    n->hwaddr_len = sizeof(g_mac);
    memcpy(n->hwaddr, g_mac, sizeof(g_mac));
    n->flags = NETIF_FLAG_BROADCAST | NETIF_FLAG_ETHARP | NETIF_FLAG_IGMP;
    n->output = etharp_output;
    n->linkoutput = linkOutput;
    return ERR_OK;
}

void onDhcp(void *, udp_pcb *pcb, pbuf *p, const ip_addr_t *, u16_t) {
    static uint8_t in[600], out[kDhcpReplySize];
    const size_t n = dhcpReply(in, pbuf_copy_partial(p, in, sizeof(in), 0), kBoardIp, kHostIp, out);
    pbuf_free(p);
    if (n == 0) {
        return;
    }
    if (pbuf *reply = pbuf_alloc(PBUF_TRANSPORT, (u16_t)n, PBUF_RAM)) {
        pbuf_take(reply, out, (u16_t)n);
        udp_sendto_if(pcb, reply, IP_ADDR_BROADCAST, 68, &g_netif);
        pbuf_free(reply);
    }
}

void usbDescriptor(int itf, uint8_t *dst, int len, void *) {
    const uint8_t desc[TUD_CDC_NCM_DESC_LEN] = {TUD_CDC_NCM_DESCRIPTOR(
        (uint8_t)itf, g_strName, g_strMac, g_epNotify, 64, g_epOut, g_epIn, CFG_TUD_NET_ENDPOINT_SIZE, CFG_TUD_NET_MTU)};
    memcpy(dst, desc, len);
}

// Adds the network adapter to the USB device, beside the serial port. This early in
// setup() the computer has not read the device's description yet.
void addToUsb() {
    pico_unique_board_id_t id;
    pico_get_unique_board_id(&id);
    g_mac[0] = 0x06;  // locally administered; the computer's side has 02 here
    memcpy(g_mac + 1, id.id + PICO_UNIQUE_BOARD_ID_SIZE_BYTES - 5, 5);
    snprintf(g_hostMac, sizeof(g_hostMac), "02%02X%02X%02X%02X%02X", g_mac[1], g_mac[2], g_mac[3], g_mac[4], g_mac[5]);
    USB.disconnect();
    g_epIn = USB.registerEndpointIn();
    g_epOut = USB.registerEndpointOut();
    g_epNotify = USB.registerEndpointIn();
    g_strName = USB.registerString("PiEBV network");
    g_strMac = USB.registerString(g_hostMac);
    USB.registerInterface(2, usbDescriptor, nullptr, TUD_CDC_NCM_DESC_LEN, 3, 0);  // 3: after the serial port
    USB.connect();
}

}  // namespace

// Stands before the driver's function of this name (-Wl,--wrap in platformio.ini).
// Windows 11 since KB5124008 does not start an adapter with the divisors of 1 that the
// driver of the pinned core reports. 4 is what the driver does (TUD_NCM_ALIGNMENT).
// Fixed in TinyUSB #3914: remove this with a core that has it.
extern "C" bool __real_netd_control_xfer_cb(uint8_t port, uint8_t stage, const tusb_control_request_t *request);
extern "C" bool __wrap_netd_control_xfer_cb(uint8_t port, uint8_t stage, const tusb_control_request_t *request) {
    if (stage != CONTROL_STAGE_SETUP || request->bmRequestType_bit.type != TUSB_REQ_TYPE_CLASS ||
        request->bRequest != NCM_GET_NTB_PARAMETERS) {
        return __real_netd_control_xfer_cb(port, stage, request);
    }
    static ntb_parameters_t p;
    p = {};
    p.wLength = sizeof(p);
    p.bmNtbFormatsSupported = 1;  // 16-bit
    p.dwNtbInMaxSize = CFG_TUD_NCM_IN_NTB_MAX_SIZE;
    p.wNdbInDivisor = p.wNdbInAlignment = 4;
    p.dwNtbOutMaxSize = CFG_TUD_NCM_OUT_NTB_MAX_SIZE;
    p.wNdbOutDivisor = p.wNdbOutAlignment = 4;
    p.wNtbOutMaxDatagrams = CFG_TUD_NCM_OUT_MAX_DATAGRAMS_PER_NTB;
    return tud_control_xfer(port, request, &p, sizeof(p));
}

// TinyUSB's callbacks. They run with USB.mutex held, also from the USB interrupt.
bool tud_network_recv_cb(const uint8_t *src, uint16_t size) {
    if (g_in.len) {
        return false;  // the driver keeps the frame until tud_network_recv_renew()
    }
    if (size <= sizeof(g_in.data)) {
        memcpy(g_in.data, src, size);
        __compiler_memory_barrier();
        g_in.len = size;
    }
    return true;
}

uint16_t tud_network_xmit_cb(uint8_t *dst, void *ref, uint16_t) {
    const Frame &f = *(const Frame *)ref;
    memcpy(dst, f.data, f.len);
    return f.len;
}

namespace usbnet {

void begin() {
    addToUsb();
    lwip_init();  // the core lets only the first call through
    __startEthernetContext();
    LWIPMutex lock;
    ip4_addr_t ip, mask;
    IP4_ADDR(&ip, kBoardIp[0], kBoardIp[1], kBoardIp[2], kBoardIp[3]);
    IP4_ADDR(&mask, 255, 255, 255, 0);
    netif_add(&g_netif, &ip, &mask, IP4_ADDR_ANY4, nullptr, netifInit, ethernet_input);
    netif_set_link_up(&g_netif);
    netif_set_up(&g_netif);
    if (udp_pcb *pcb = udp_new()) {
        udp_bind(pcb, IP_ANY_TYPE, 67);
        udp_bind_netif(pcb, &g_netif);  // never on the Wi-Fi network
        udp_recv(pcb, onDhcp, nullptr);
    }
}

void service() {
    for (int i = 0; i < 4; ++i) {  // a limit: the other links get their turn
        if (g_in.len) {
            LWIPMutex lock;
            if (pbuf *p = pbuf_alloc(PBUF_RAW, g_in.len, PBUF_POOL)) {
                pbuf_take(p, g_in.data, g_in.len);
                if (g_netif.input(p, &g_netif) != ERR_OK) {
                    pbuf_free(p);
                }
            }
            g_in.len = 0;
        }
        CoreMutex usb(&USB.mutex, false);
        if (!usb) {
            break;
        }
        while (g_outTail != g_outHead) {
            Frame &f = g_out[g_outTail % kOutFrames];
            if (tud_ready()) {  // else there is no computer: the frame is dropped
                if (!tud_network_can_xmit(f.len)) {
                    break;  // again in the next pass
                }
                tud_network_xmit(&f, 0);
            }
            g_outTail = g_outTail + 1;
        }
        if (!g_in.len) {
            tud_network_recv_renew();
        }
        if (!g_in.len) {
            break;
        }
    }
    LWIPMutex lock;
    sys_check_timeouts();  // the core runs lwIP's timers for its own interfaces only
}

bool inputIsUsb() {
    return ip_current_input_netif() == &g_netif;
}

}  // namespace usbnet

#endif

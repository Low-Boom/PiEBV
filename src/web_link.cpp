#include "web_link.h"

#if defined(ARDUINO_RASPBERRY_PI_PICO_2W) || defined(PIEBV_NET_CHECK)

#include <algorithm>
#include <lwip/tcp.h>
#include <lwip_wrap.h>  // LWIPMutex
#include <strings.h>    // strncasecmp
#include "usb_net.h"
#include "web_page.h"   // kWebPage, kWebPageLen: made by tools/web_page.py
#include "wifi_config.h"  // kNetHostname

// The lwIP callbacks only copy input and note what happened. Everything else is done
// from loop() in service(), with the lwIP lock held.

namespace {

// lwIP has 5 connection blocks in all; the command link (tcp_link.cpp) needs some too.
constexpr int kSlots = 3;
constexpr size_t kRequestMax = 3072;  // headers and body
constexpr size_t kReplyMax = 4096;
// Unacknowledged bytes in lwIP, for one connection and for all: its 16 kB heap is shared
// with the command link and DHCP (see kMaxQueued in tcp_link.cpp).
constexpr int kMaxQueued = 2 * TCP_MSS, kMaxQueuedAll = 3 * TCP_MSS;
constexpr uint32_t kIdleMs = 5000;         // for the whole request, and for progress of the reply
constexpr uint8_t kClosingPollTicks = 10;  // x 0.5 s: a close that its host does not finish

enum class State : uint8_t { Free, Reading, Ready, Running, Sending };

struct Slot {
    State state = State::Free;
    tcp_pcb *pcb = nullptr;   // nullptr: the connection is gone
    bool peerClosed = false;  // the host closed its sending side
    bool usb = false;         // the host is on the USB cable
    uint32_t lastMs = 0;      // accepted, or bytes of the reply queued
    char rx[kRequestMax + 1];
    size_t rxLen = 0, bodyAt = 0, bodyLen = 0, bodyPos = 0;
    char tx[kReplyMax];
    size_t txLen = 0;
    bool txFull = false;
    char head[256];
    size_t headLen = 0, sent = 0;  // sent: of the head, then of the content
    const uint8_t *content = nullptr;
    size_t contentLen = 0;
};
Slot g_slots[kSlots];
Slot *g_run = nullptr;        // the request that the protocol is reading
tcp_pcb *g_listen = nullptr;  // made once and kept, see tcp_link.cpp
bool g_radioUp = false;

// Replies go to memory, so they never wait.
class WebSink final : public ReplySink {
public:
    bool connected() override { return g_run != nullptr; }
    int room() override { return (int)kReplyMax; }
    size_t write(const uint8_t *buf, size_t n) override {
        if (!g_run) {  // the radio went off under the request
            return n;
        }
        if (n > kReplyMax - g_run->txLen) {
            g_run->txFull = true;  // the host gets an error, not a part of the replies
        } else {
            memcpy(g_run->tx + g_run->txLen, buf, n);
            g_run->txLen += n;
        }
        return n;
    }
};
WebSink g_sink;
ProtocolLink g_link(g_sink, false), g_usbLink(g_sink, true);

// ---------------------------------------------------------------- lwIP callbacks
err_t onRecv(void *arg, tcp_pcb *pcb, pbuf *p, err_t) {
    Slot &s = *(Slot *)arg;
    if (!p) {
        s.peerClosed = true;
        return ERR_OK;
    }
    if (s.state == State::Reading) {
        for (const pbuf *q = p; q; q = q->next) {
            const size_t left = kRequestMax - s.rxLen, n = q->len < left ? q->len : left;
            memcpy(s.rx + s.rxLen, q->payload, n);
            s.rxLen += n;
        }
        // lastMs stays: the time limit is for the whole request, not for each piece of it
    }
    tcp_recved(pcb, p->tot_len);
    pbuf_free(p);
    return ERR_OK;
}

void onErr(void *arg, err_t) {  // lwIP has already freed the connection
    ((Slot *)arg)->pcb = nullptr;
}

err_t onClosingPoll(void *, tcp_pcb *pcb) {
    tcp_poll(pcb, nullptr, 0);
    tcp_abort(pcb);
    return ERR_ABRT;
}

void detach(tcp_pcb *pcb) {
    tcp_arg(pcb, nullptr);
    tcp_recv(pcb, nullptr);
    tcp_err(pcb, nullptr);
}

void resetConn(Slot &s) {
    if (tcp_pcb *pcb = s.pcb) {
        s.pcb = nullptr;
        detach(pcb);
        tcp_abort(pcb);
    }
}

err_t onAccept(void *, tcp_pcb *pcb, err_t err) {
    if (err != ERR_OK || !pcb) {
        return ERR_VAL;
    }
    Slot *slot = nullptr;
    for (Slot &s : g_slots) {
        // Browsers open spare connections and send nothing on them: such a one gives way.
        if (s.state == State::Free) {
            slot = &s;
            break;
        }
        if (s.state == State::Reading && s.rxLen == 0) {
            slot = &s;
        }
    }
    const bool usb = usbnet::inputIsUsb();
    if ((!usb && !g_radioUp) || !slot) {
        tcp_abort(pcb);
        return ERR_ABRT;
    }
    resetConn(*slot);
    slot->pcb = pcb;
    slot->usb = usb;
    slot->peerClosed = false;
    slot->rxLen = 0;
    slot->lastMs = millis();
    slot->state = State::Reading;
    tcp_arg(pcb, slot);
    tcp_recv(pcb, onRecv);
    tcp_err(pcb, onErr);
    // lwIP repeats a lost segment of a new connection after 3 s, and each request is a new
    // connection. Start at 1 tick (0.5 s); lwIP still doubles it for each repeat.
    pcb->rto = pcb->sv = 1;
    return ERR_OK;
}

// ---------------------------------------------------------------- from loop()
void respond(Slot &s, const char *status, const char *headers, const void *content, size_t len) {
    s.headLen = (size_t)snprintf(s.head, sizeof(s.head),
                                 "HTTP/1.1 %s\r\nContent-Length: %u\r\nConnection: close\r\n"
                                 "Cache-Control: no-store\r\n%s\r\n",
                                 status, (unsigned)len, headers);
    s.content = (const uint8_t *)content;
    s.contentLen = len;
    s.sent = 0;
    s.lastMs = millis();
    s.state = State::Sending;
}

void respondText(Slot &s, const char *status, const char *text) {
    respond(s, status, "Content-Type: text/plain; charset=utf-8\r\n", text, strlen(text));
}

// The value of a request header, or nullptr. `name` includes the colon.
const char *header(const Slot &s, const char *name) {
    const size_t n = strlen(name);
    for (const char *line = strstr(s.rx, "\r\n"); line && line + 2 < s.rx + s.bodyAt; line = strstr(line + 2, "\r\n")) {
        if (strncasecmp(line + 2, name, n) == 0) {
            return line + 2 + n;
        }
    }
    return nullptr;
}

// True if the Host header holds an address or the board's own name. A page of another
// site can make its own DNS name point at the board (DNS rebinding). The browser then
// lets that page send any header, but it puts the page's name here.
bool ownHost(const char *h) {
    if (!h) {
        return false;
    }
    h += strspn(h, " ");
    const size_t n = strcspn(h, "\r"), name = sizeof(kNetHostname) - 1;
    if (n && (h[0] == '[' || strspn(h, "0123456789.:") == n)) {
        return true;
    }
    if (strncasecmp(h, kNetHostname, name) != 0) {
        return false;
    }
    const char *rest = h + name;  // "", ".local", and a port
    if (strncasecmp(rest, ".local", 6) == 0) {
        rest += 6;
    }
    return rest == h + n || *rest == ':';
}

// Acts on a request once it is complete.
void parse(Slot &s) {
    s.rx[s.rxLen] = '\0';
    const char *end = strstr(s.rx, "\r\n\r\n");
    if (!end) {
        if (s.rxLen == kRequestMax) {
            respondText(s, "431 Request Header Fields Too Large", "the request is too long\n");
        }
        return;
    }
    s.bodyAt = (size_t)(end - s.rx) + 4;
    if (strncmp(s.rx, "GET / ", 6) == 0 || strncmp(s.rx, "GET /?", 6) == 0) {
        // No framing: a page of another site could place its own content over the ARM button.
        respond(s, "200 OK",
                "Content-Type: text/html; charset=utf-8\r\nContent-Encoding: gzip\r\nX-Frame-Options: DENY\r\n",
                kWebPage, kWebPageLen);
        return;
    }
    if (strncmp(s.rx, "POST /scpi ", 11) != 0) {
        respondText(s, "404 Not Found", "not found\n");
        return;
    }
    if (!header(s, "X-PiEBV:")) {
        respondText(s, "403 Forbidden", "the header X-PiEBV is missing\n");
        return;
    }
    if (!ownHost(header(s, "Host:"))) {
        respondText(s, "403 Forbidden", "open the page with the address of the board, or with piebv.local\n");
        return;
    }
    const char *length = header(s, "Content-Length:");
    if (!length) {
        respondText(s, "411 Length Required", "Content-Length is missing\n");
        return;
    }
    s.bodyLen = strtoul(length, nullptr, 10);
    if (s.bodyLen > kRequestMax - s.bodyAt) {
        respondText(s, "413 Content Too Large", "the request is too long\n");
        return;
    }
    if (s.rxLen >= s.bodyAt + s.bodyLen) {
        s.state = State::Ready;
    }
}

int queued(const Slot &s) {
    return s.pcb ? TCP_SND_BUF - (int)tcp_sndbuf(s.pcb) : 0;
}

// Queues what lwIP can take now; closes the connection when the host has acknowledged it
// all. Until then its bytes count in queued(); service() resets a host that never does.
void send(Slot &s) {
    const size_t total = s.headLen + s.contentLen;
    bool wrote = false;
    while (s.sent < total) {
        const bool inHead = s.sent < s.headLen;
        const size_t left = inHead ? s.headLen - s.sent : total - s.sent;
        int all = 0;
        for (const Slot &other : g_slots) {
            all += queued(other);
        }
        const int room = std::min(kMaxQueued - queued(s), kMaxQueuedAll - all);
        const size_t n = left < TCP_MSS ? left : TCP_MSS;
        if (room < (int)n ||
            tcp_write(s.pcb, inHead ? (const void *)(s.head + s.sent) : s.content + (s.sent - s.headLen), (u16_t)n,
                      TCP_WRITE_FLAG_COPY) != ERR_OK) {
            break;  // again in the next pass
        }
        s.sent += n;
        wrote = true;
    }
    if (wrote) {
        s.lastMs = millis();
        tcp_output(s.pcb);
    }
    if (s.sent == total && queued(s) == 0) {
        tcp_pcb *pcb = s.pcb;
        s.pcb = nullptr;
        s.state = State::Free;
        detach(pcb);
        tcp_poll(pcb, onClosingPoll, kClosingPollTicks);
        if (tcp_close(pcb) != ERR_OK) {  // sends the queued bytes, then FIN
            tcp_poll(pcb, nullptr, 0);
            tcp_abort(pcb);
        }
    }
}

}  // namespace

namespace weblink {

bool start(uint16_t port) {
    LWIPMutex lock;
    if (!g_listen) {
        tcp_pcb *pcb = tcp_new();
        if (!pcb) {
            return false;
        }
        tcp_pcb *listen = tcp_bind(pcb, IP_ANY_TYPE, port) == ERR_OK ? tcp_listen_with_backlog(pcb, kSlots) : nullptr;
        if (!listen) {
            tcp_close(pcb);
            return false;
        }
        g_listen = listen;
        tcp_accept(listen, onAccept);
    }
    return true;
}

void radioUp() {
    LWIPMutex lock;
    g_radioUp = true;
}

void radioDown(bool keepInput) {
    LWIPMutex lock;
    g_radioUp = false;
    for (Slot &s : g_slots) {
        if (s.usb) {
            continue;  // one of them can be the request that switches the radio
        }
        resetConn(s);
        if (!keepInput) {
            s.state = State::Free;
        }
    }
    if (!keepInput && g_run && !g_run->usb) {
        g_run = nullptr;
    }
}

void service() {
    LWIPMutex lock;
    if (g_run && g_run->bodyPos > g_run->bodyLen) {  // read to its end: the replies are complete
        Slot &s = *g_run;
        g_run = nullptr;
        if (s.txFull) {
            respondText(s, "500 Internal Server Error", "the commands were run, but their replies are too long\n");
        } else {
            respond(s, "200 OK", "Content-Type: text/plain; charset=utf-8\r\n", s.tx, s.txLen);
        }
    }
    for (Slot &s : g_slots) {
        if (s.state == State::Reading && s.rxLen) {
            parse(s);
        }
        if (s.state == State::Ready && !g_run) {
            s.bodyPos = s.txLen = 0;
            s.txFull = false;
            s.state = State::Running;
            g_run = &s;
            link().reset();
        }
        if (s.state == State::Sending && s.pcb) {
            send(s);
        }
        if (s.state == State::Reading || s.state == State::Sending) {
            if (!s.pcb || (s.state == State::Reading && s.peerClosed) || millis() - s.lastMs >= kIdleMs) {
                resetConn(s);
                s.state = State::Free;
            }
        }
    }
}

// No lock: the callbacks do not touch the text of a request that is being run.
int read() {
    if (!inputPending()) {
        return -1;
    }
    Slot &s = *g_run;
    const size_t i = s.bodyPos++;
    return i < s.bodyLen ? (uint8_t)s.rx[s.bodyAt + i] : '\n';  // ends the last line in any case
}

bool inputPending() {
    return g_run && g_run->bodyPos <= g_run->bodyLen;
}

ProtocolLink &link() {
    return g_run && g_run->usb ? g_usbLink : g_link;
}

}  // namespace weblink

#endif

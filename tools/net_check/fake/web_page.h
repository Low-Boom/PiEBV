#pragma once
// Stand-in for the page that tools/web_page.py makes: longer than lwIP's send buffer.
#include <cstddef>
#include <cstdint>
constexpr uint8_t kWebPage[20000] = {'P', 'A', 'G', 'E'};
constexpr size_t kWebPageLen = sizeof(kWebPage);

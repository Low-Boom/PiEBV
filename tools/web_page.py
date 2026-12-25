# PlatformIO post script: packs the control page (tools/piebv_gui/static) into one gzip file
# and writes it as web_page.h in the build directory, for src/web_link.cpp. One file,
# because the board serves few connections at a time.
import gzip
import os

Import("env", "projenv")  # noqa: F821 -- provided by PlatformIO's SCons environment

static = os.path.join(env.subst("$PROJECT_DIR"), "tools", "piebv_gui", "static")  # noqa: F821


def read(name):
    with open(os.path.join(static, name), encoding="utf-8") as f:
        return f.read()


page = read("index.html")
for name in ("board.js", "app.js"):
    if "</script" in read(name).lower():  # it would end the inlined script early
        raise SystemExit("web_page.py: " + name + " must not contain </script")
for tag, content in (
    ('<link rel="stylesheet" href="style.css">', "<style>" + read("style.css") + "</style>"),
    ('<script src="app.js"></script>', "<script>" + read("board.js") + "</script><script>" + read("app.js") + "</script>"),
):
    if page.count(tag) != 1:
        raise SystemExit("web_page.py: index.html must have one " + tag)
    page = page.replace(tag, content)
data = gzip.compress(page.encode("utf-8"), 9, mtime=0)  # mtime 0: the same source gives the same image

out = env.subst("$BUILD_DIR")  # noqa: F821
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "web_page.h"), "w") as f:
    f.write("#pragma once\n#include <cstddef>\n#include <cstdint>\nconstexpr uint8_t kWebPage[] = {%s};\n"
            "constexpr size_t kWebPageLen = sizeof(kWebPage);\n" % ",".join(map(str, data)))
projenv.Append(CPPPATH=[out])  # noqa: F821
print("PiEBV control page: %d bytes" % len(data))

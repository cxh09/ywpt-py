"""
打开登录页 http://172.16.1.128/eop/cms/login,
1) 脚本自动填账号 + 密码
2) 检测验证码字段是否出现,出现就停下等用户手动输
3) 没出现验证码就脚本点登录

用法:
    python main.py <账号> <明文密码>            # 默认 headless
    python main.py <账号> <明文密码> --no-headless # 有头(调试用)

注意:
    启动时自动把 PLAYWRIGHT_BROWSERS_PATH 设为脚本所在目录,
    这样会自动用 ./Chromium/ 下的浏览器,不用手动设环境变量。
"""
import os
import sys

# 必须在 import playwright 之前设置,否则它会用默认路径查找浏览器
# PyInstaller 打包后,__file__ 指向 _internal/main.py 临时目录,所以用 sys.executable 拿 exe 所在目录
if getattr(sys, "frozen", False):
    # PyInstaller 打包后:frozen=True,executable 是 ywpt.exe 的绝对路径
    _BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    # 普通 Python 运行:__file__ 是 main.py 的绝对路径
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_BROWSERS_DIR = os.path.join(_BASE_DIR, "Chromium")
if os.path.isdir(_BROWSERS_DIR):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = _BROWSERS_DIR
    print(f"[info] 浏览器目录: {_BROWSERS_DIR}")
else:
    print(f"[warn] 未找到浏览器目录 {_BROWSERS_DIR},将用 playwright 默认路径")

from playwright.sync_api import sync_playwright


LOGIN_PAGE_URL = (
    "http://172.16.1.128/eop/cms/login?service=http://172.16.1.128/eop/index.do"
)

# === XPath(你给) ===
XPATH_USERNAME = "/html/body/div[1]/div[2]/form/div[4]/div[2]/input"
XPATH_PASSWORD = "/html/body/div[1]/div[2]/form/div[5]/div[2]/input[1]"
XPATH_CAPTCHA = "/html/body/div[1]/div[2]/form/div[6]/div/input"
XPATH_LOGIN_BTN = "/html/body/div[1]/div[2]/form/div[7]/a"
XPATH_CAPTCHA_IMG = "/html/body/div[1]/div[2]/form/div[6]/a/img"
# 登录后目标页上的链接(异步加载,点 img)
XPATH_AFTER_LOGIN_LINK = "/html/body/div[4]/div/ul/li[1]/a/img"

# 登录成功后,要等浏览器跳到这个 URL(前缀)再点链接
TARGET_URL_PREFIX = (
    "http://172.16.1.128/trms/modules/home/index.do"
)


def main() -> None:
    # 默认 headless,有头需要传 --no-headless
    headless = "--no-headless" not in sys.argv
    # 收集位置参数:第一个是账号,第二个是密码
    positional = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
    if len(positional) < 1:
        print("[error] 缺少账号,用: python main.py <账号> <明文密码>")
        return
    if len(positional) < 2:
        print("[error] 缺少密码,用: python main.py <账号> <明文密码>")
        return
    username = positional[0]
    password_plain = positional[1]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.goto(LOGIN_PAGE_URL, wait_until="domcontentloaded")

        # === 1. 填账号 ===
        page.locator(f"xpath={XPATH_USERNAME}").fill(username)
        print(f"[info] 已填账号: {username}")

        # === 2. 填密码 ===
        page.locator(f"xpath={XPATH_PASSWORD}").fill(password_plain)
        print("[info] 已填密码")

        # === 3. 判断是否有验证码 ===
        captcha_count = page.locator(f"xpath={XPATH_CAPTCHA}").count()
        if captcha_count > 0:
            # === 有验证码 → 拉图片到本地 + 停下让用户手动输 ===
            try:
                # 走 img 元素的 src 直接 GET,带当前 session 的 cookie
                src = page.locator(f"xpath={XPATH_CAPTCHA_IMG}").get_attribute("src")
                if src:
                    # src 可能是 /eop/cms/do.images 这种相对路径
                    if src.startswith("/"):
                        from urllib.parse import urljoin
                        src = urljoin(page.url, src)
                    # 走当前 BrowserContext 的 request API(自动带 cookie)
                    resp = context.request.get(src)
                    if resp.ok:
                        with open("captcha.png", "wb") as f:
                            f.write(resp.body())
                        print(f"[info] 验证码图片已下载到: {os.path.abspath('captcha.png')}")
                    else:
                        print(f"[warn] 验证码图片下载失败: status={resp.status}")
            except Exception as exc:
                print(f"[warn] 拉验证码图片异常: {exc}")

            print("\n[info] 检测到验证码字段,浏览器已停在登录页")
            print("[info] 请在浏览器里手动输入验证码并点击登录按钮")
            print("[info] 浏览器关闭后程序自动结束")
            # 阻塞直到浏览器关闭
            try:
                page.wait_for_event("close", timeout=0)
            except Exception:
                pass
        else:
            # === 没验证码 → 脚本点登录 ===
            page.locator(f"xpath={XPATH_LOGIN_BTN}").click()
            print("[info] 已点登录")

            # === 等待跳到目标页 ===
            print(f"[info] 等待跳转到 {TARGET_URL_PREFIX} ...")
            waited_ms = 0
            poll_ms = 500
            max_wait_ms = 30_000  # 30s
            while not page.url.startswith(TARGET_URL_PREFIX):
                page.wait_for_timeout(poll_ms)
                waited_ms += poll_ms
                if waited_ms > max_wait_ms:
                    print(f"[warn] 等待超时,当前 URL: {page.url}")
                    break
            print(f"[info] 当前 URL: {page.url}")

            # === 点击目标页的链接(异步加载,等元素出现) ===
            try:
                link_locator = page.locator(f"xpath={XPATH_AFTER_LOGIN_LINK}")
                # 等元素出现并可见,异步加载最多 30s
                print(f"[info] 等待链接元素 {XPATH_AFTER_LOGIN_LINK} 出现...")
                link_locator.first.wait_for(state="visible", timeout=30_000)
                link_locator.first.click()
                print("[info] 已点击登录后链接")
                # 等待跳转稳定
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=15000)
                except Exception:
                    pass
                print(f"[info] 跳转后 URL: {page.url}")
            except Exception as exc:
                print(f"[error] 等待/点击链接异常: {exc}")

            # === 提取页面里所有 m3u8 URL(用于后续下载) ===
            try:
                # 用 re 在整页 HTML 文本里匹配
                import re
                html = page.content()
                m3u8_urls = re.findall(r'https?://[^\s"\'<>]+\.m3u8', html)
                if m3u8_urls:
                    # 去重保序,只保留最后一条
                    seen = set()
                    uniq = []
                    for u in m3u8_urls:
                        if u not in seen:
                            seen.add(u)
                            uniq.append(u)
                    last = uniq[-1]
                    print(f"\n[info] 在页面里找到 {len(m3u8_urls)} 条 .m3u8 URL")
                    print(f"[info] 只保留最后一条:")
                    print(f"  {last}")
                else:
                    print("\n[info] 页面里没有找到 .m3u8 URL")
                    # 把 HTML 落盘方便排查
                    with open("target_page.html", "w", encoding="utf-8") as f:
                        f.write(html)
                    print("[saved] 已把页面 HTML 写入 target_page.html")
            except Exception as exc:
                print(f"[error] 提取 m3u8 异常: {exc}")

            print("[info] 任务完成,关闭浏览器")

        context.close()
        browser.close()


if __name__ == "__main__":
    main()

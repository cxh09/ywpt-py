# ywpt-py

自动化登录教学资源云平台,获取 m3u8 视频播放地址。

## 功能

1. 登录 `http://172.16.1.128/eop/cms/login`
2. 跳转到 `http://172.16.1.128/trms/modules/home/index.do`
3. 点击首个课程链接,进入播放页
4. 抓取页面里的 m3u8 URL(取最后一条)
5. 自动关闭浏览器 + 清理缓存

## 用法

```powershell
# 默认 headless
python main.py <账号> <明文密码>

# 有头(调试)
python main.py <账号> <明文密码> --no-headless
```

## 安装

```powershell
# 1. 装 playwright(国内清华源)
pip install playwright -i https://pypi.tuna.tsinghua.edu.cn/simple

# 2. 装 chromium-headless-shell(国内 npmmirror 源)
$env:PLAYWRIGHT_DOWNLOAD_HOST = "https://npmmirror.com/mirrors/playwright"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\Chromium"
python -m playwright install chromium-headless-shell
```

## 打包

```powershell
pyinstaller --noconfirm --clean --name ywpt main.py
Copy-Item -Path "Chromium" -Destination "dist\ywpt\Chromium" -Recurse -Force
```

## 输出

```
[info] 浏览器目录: ...\dist\ywpt\Chromium
[info] 已填账号: 高三2班
[info] 已填密码
[info] 已点登录
[info] 等待跳转到 http://172.16.1.128/trms/modules/home/index.do ...
[info] 当前 URL: http://172.16.1.128/trms/modules/home/index.do?...
[info] 等待链接元素 ... 出现...
[info] 已点击登录后链接
[info] 跳转后 URL: http://172.16.1.128/trms/video/playback.do?...
[info] 在页面里找到 N 条 .m3u8 URL
[info] 只保留最后一条:
  http://172.16.1.128:84/.../playback.m3u8
[info] 任务完成,关闭浏览器
[info] 清理浏览器缓存...
```

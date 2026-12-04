# -*- coding: utf-8 -*-
"""shot_clip.py — 按纵向区间截一段页面，用来检查「前后版面是否一致」。

整页图 18000px 长，缩到能看的尺寸就糊了；这里只截指定的一段，
或者按 CSS 选择器的 rect 自动算区间（-s 传选择器）。

用法：
  python shot_clip.py <html> <out.png> [width] [y0] [h] [selector]
例：
  python shot_clip.py ../site/index.html ../.workbuddy/tmp/c1.png 1100 0 1600
  python shot_clip.py ../site/index.html ../.workbuddy/tmp/c2.png 1100 0 0 ".sd"
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request

os.environ['no_proxy'] = '*'
os.environ['NO_PROXY'] = '*'

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
PORT = 9334


def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 1100
    y0 = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    hh = int(sys.argv[5]) if len(sys.argv) > 5 else 1600
    sel = sys.argv[6] if len(sys.argv) > 6 else ''
    url = 'file:///' + os.path.abspath(src).replace('\\', '/')

    p = subprocess.Popen([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                          '--remote-debugging-port=%d' % PORT, 'about:blank'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(40):
            try:
                j = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % PORT, timeout=2))
                ws_url = j[0]['webSocketDebuggerUrl']
                break
            except Exception:
                time.sleep(0.4)
        if not ws_url:
            print('连不上 DevTools')
            return 1

        import websocket
        ws = websocket.create_connection(ws_url, timeout=40)
        n = [0]

        def cmd(method, **kw):
            n[0] += 1
            ws.send(json.dumps({'id': n[0], 'method': method, 'params': kw}))
            while True:
                r = json.loads(ws.recv())
                if r.get('id') == n[0]:
                    return r

        cmd('Page.enable')
        cmd('Emulation.setDeviceMetricsOverride', width=width, height=900,
            deviceScaleFactor=2, mobile=width < 640)
        cmd('Page.navigate', url=url)
        time.sleep(4)

        if sel:
            js = ("(function(){var e=document.querySelector(%s);if(!e)return null;"
                  "var r=e.getBoundingClientRect();"
                  "return [r.top+window.scrollY, r.height];})()" % json.dumps(sel))
            v = cmd('Runtime.evaluate', expression=js, returnByValue=True)['result']['result'].get('value')
            if v:
                y0, hh = int(v[0]) - 24, int(v[1]) + 48
                print('选择器 %s → y=%d h=%d' % (sel, y0, hh))
            else:
                print('选择器没命中：%s' % sel)
                return 1

        cmd('Emulation.setDeviceMetricsOverride', width=width,
            height=min(y0 + hh + 40, 20000), deviceScaleFactor=2, mobile=width < 640)
        time.sleep(1.2)
        r = cmd('Page.captureScreenshot', captureBeyondViewport=True, format='png',
                clip={'x': 0, 'y': y0, 'width': width, 'height': hh, 'scale': 1})
        open(dst, 'wb').write(base64.b64decode(r['result']['data']))
        print('写出 %s（x=0 y=%d %dx%d）' % (dst, y0, width, hh))
        ws.close()
        return 0
    finally:
        p.terminate()


if __name__ == '__main__':
    sys.exit(main())

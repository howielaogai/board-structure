# -*- coding: utf-8 -*-
"""用 CDP 模拟真手机视口（390x844, dsf=2）截整页图，供手机上验收版式。

headless Chrome 的 --window-size 最小只到 500px，直接用会按 500 布局再裁切，
看着像「内容被切掉」，其实并没有。要真机效果必须走 Emulation。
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
PORT = 9333


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else '_mobile.png'
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 390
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
        cmd('Emulation.setDeviceMetricsOverride', width=width, height=844,
            deviceScaleFactor=2, mobile=True)
        cmd('Page.navigate', url=url)
        time.sleep(4)
        r = cmd('Runtime.evaluate', expression='document.documentElement.scrollHeight',
                returnByValue=True)
        h = int(r['result']['result']['value'] or 2000)
        cw = cmd('Runtime.evaluate', expression='document.documentElement.clientWidth',
                 returnByValue=True)['result']['result']['value']
        cmd('Emulation.setDeviceMetricsOverride', width=width, height=min(h, 20000),
            deviceScaleFactor=2, mobile=True)
        time.sleep(1.5)
        r = cmd('Page.captureScreenshot', captureBeyondViewport=True, format='png')
        open(dst, 'wb').write(base64.b64decode(r['result']['data']))
        print('写出 %s（页面高 %d，clientWidth=%s）' % (dst, h, cw))
        ws.close()
        return 0
    finally:
        p.terminate()


if __name__ == '__main__':
    sys.exit(main())

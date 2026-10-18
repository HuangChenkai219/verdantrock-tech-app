"""Build source/native contact sheets and per-page pixel evidence, without masks."""
from pathlib import Path
import json
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
evidence = root/'evidence'
native = json.loads((evidence/'native-verification.json').read_text(encoding='utf-8'))
assert native.get('completed') and len(native['routes']) == 22
items = native['routes'] + native['extra']
out = evidence/'visual-contact-sheets'
out.mkdir(exist_ok=True)
for offset in range(0,len(items),6):
    sheet = Image.new('RGB',(1440,744),'#dde1e4')
    draw = ImageDraw.Draw(sheet)
    for i,item in enumerate(items[offset:offset+6]):
        x=(i%2)*720; y=(i//2)*248
        name=item['filename']
        draw.text((x+4,y+4),f"{name} | baseline / Windows Tauri",fill='black')
        for n,folder in enumerate(['baseline/screenshots','actual/native']):
            im=Image.open(evidence/folder/name).convert('RGB').resize((360,225))
            sheet.paste(im,(x+n*360,y+22))
    sheet.save(out/f'comparison-{offset//6+1}.png')
lines=['# D1 页面视觉与交互检查','',
       '默认内容区 1440×900 / DPR1；系统物理缩放200%，截图按CSS像素采集。左为批准旧dist，右为Windows WebView2。',
       '源码原样重建 JS/CSS 字节一致，全部原CSS文件保持不变。下列是无mask、无容差的原始像素差异，差异率不等于回归率；未通过提高阈值或更新基准宣称匹配。',
       '', '| 页面/状态 | 原始不同像素 | 比例 | 判定 |', '|---|---:|---:|---|']
for item in items:
    name=item.get('route',item['filename'])
    reason='结构/样式保留；系统控件/抗锯齿/动态状态及Mock标识差异待确认'
    if name.startswith('/settings') or name=='00-login.png': reason='结构/样式保留；批准范围内演示/未接入说明文案变化，含平台差异'
    lines.append(f"| {name} | {item['differentPixels']} | {item['fraction']:.4%} | {reason} |")
lines += ['', '已实际通过：22页五主导航；任务Modal打开/取消、非模态Drawer及Esc；深色切换；演示登录/无密码持久化；业务Toast诚实反馈；外部网站阻断。',
          '1280×800、1920×1080、1024×700为CDP内容区布局验证，不能替代操作系统窗口验证。',
          '原模板文件库横向溢出、密集表格横滚保留；未改列宽、重排版或删除页面。未穷举所有按钮、拖动、表单校验、Tabs及研发视图的组合。',
          '平台差异为工程评估，最终视觉接受仍由用户确认；没有将全部页面记为逐像素matched。']
(root/'VISUAL_CHECKS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(f'{len(items)} states; {len(list(out.glob("*.png")))} contact sheets')

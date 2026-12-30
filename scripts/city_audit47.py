"""Local photo controls and before/after sheets. Run py -3.14 scripts/city_audit47.py."""
from pathlib import Path
import cv2
from PIL import Image, ImageDraw
import city_photo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/audit47'


def sheet(name, rows, width, height):
    canvas = Image.new("RGB", (width*len(rows[0]), (height+24)*len(rows)), '#14232a')
    draw = ImageDraw.Draw(canvas)
    for i, row in enumerate(rows):
        for j, (path, label) in enumerate(row):
            with Image.open(path) as im:
                im.thumbnail((width, height), Image.Resampling.LANCZOS)
                x, y = j*width, i*(height+24)
                canvas.paste(im, (x+(width-im.width)//2, y))
                draw.text((x+8, y+height+4), label, fill='white')
    canvas.save(OUT/(name+'.jpg'), quality=94)


def controls():
    OUT.mkdir(exist_ok=True, parents=True)
    details = Image.new('RGB',(1080,654))
    draw = ImageDraw.Draw(details)
    for i,(k,x,y) in enumerate([('trinity',387,340),('mermaid',740,458),('onz40',814,555),
                                ('slaskow',285,640),('gates',923,470),('bridge',720,741)]):
        a,b = i%3*360,i//3*327
        with Image.open(ROOT/f'output/renders/Warsaw_{k}.png') as im:
            details.paste(im.crop((x,y,x+360,y+300)),(a,b))
        draw.text((a+6,b+302),k,fill='white')
    details.save(OUT/'details.jpg',quality=95)
    views = sorted((ROOT/'output/renders').glob('Warsaw_*.png'))
    for i in range(0, len(views), 20):
        rows = [[(p, p.stem[7:]) for p in views[k:k+4]] for k in range(i,min(i+20,len(views)),4)]
        sheet('views'+str(i//20), rows, 300, 169)
    rows = []
    for key, x, y, z, w in [('block',178,-841,14,205), ('trinity',893,642,20,145),
                            ('dmowski40',957,-310,3,200), ('rondo',10,0,20,360)]:
        path = OUT/(key+'_ref.jpg')
        photo = city_photo.view('N',x,y,z,w,w*.84,.20)
        print(key, 'coverage', round((photo.max(axis=2)>0).mean(),3))
        cv2.imwrite(str(path), photo)
        if key != 'block' and (photo.max(axis=2)>0).mean() > .95:
            rows.append([(path, '2022 oblique looking north'), (ROOT/('output/renders/Warsaw_'+key+'.png'),key)])
    sheet('controls', rows, 560, 315)


if __name__ == '__main__':
    controls()
    import city_block47_data as roof
    roof.OUT = OUT / 'check314'
    if not (roof.OUT/'block.json').exists():
        roof.build()
    for key in ['block','theatre','rear']:
        pair = [(OUT/(key+'_'+s+('_v2' if key in ('theatre','block') and s=='after' else '')+'.png'), key+' / '+s) for s in ('before','after')]
        if all(p.exists() for p,_ in pair):
            sheet(key+'_pair', [pair], 960, 540)

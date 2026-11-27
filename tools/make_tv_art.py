"""Lokale teksttegels voor gratis televisie, zonder externe logo-downloads."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

DEST = Path(__file__).resolve().parents[1] / 'video-mod/resources/media/tv'
DEST.mkdir(parents=True, exist_ok=True)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
for key, title, sub in [('npo1','NPO 1','LIVE TELEVISIE'),('npo2','NPO 2','LIVE TELEVISIE'),('npo3','NPO 3','LIVE TELEVISIE'),('journal','NOS','JOURNAAL'),('news','NIEUWS','NOS.NL'),('regional','REGIO','DICHT BIJ HUIS'),('tv','NPO','MEER ZENDERS')]:
    im=Image.new('RGB',(420,600),'#141a25');d=ImageDraw.Draw(im)
    d.rounded_rectangle((35,70,385,290),radius=22,outline='#657185',width=3)
    d.line((165,310,255,310),fill='#657185',width=4)
    f=ImageFont.truetype(FONT,44)
    d.text((210,175),title,font=f,fill='#f2f3f6',anchor='mm')
    d.line((40,370,105,370),fill='#c63e4d',width=5)
    d.text((40,410),sub,font=ImageFont.truetype(FONT,23),fill='#e3e6ec')
    d.text((40,530),'FAMILIE KRISPIJN',font=ImageFont.truetype(FONT,20),fill='#8d98aa')
    im.save(DEST/(key+'.png'),optimize=True)

# Generates icon.png, fg.png and bg.png from plain rectangles. No fonts, images or third-party input.
from PIL import Image,ImageDraw
BG=(28,36,52,255);FG=(255,176,32,255)
def mark(img,scale,off):
    d=ImageDraw.Draw(img)
    for x0,y0,x1,y1 in ((0,0,26,100),(26,0,76,24),(26,40,62,62)):
        d.rectangle([off[0]+x0*scale,off[1]+y0*scale,off[0]+x1*scale-1,off[1]+y1*scale-1],fill=FG)
    return img
mark(Image.new('RGBA',(432,432),(0,0,0,0)),2,(140,116)).save('fg.png')
Image.new('RGBA',(432,432),BG).save('bg.png')
mark(Image.new('RGBA',(192,192),BG),1.2,(50,36)).save('icon.png')

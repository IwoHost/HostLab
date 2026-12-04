# Regenerate: python3 other/cursor/make_cursors.py other/cursor preview.png
from PIL import Image
import sys
out=sys.argv[1]
PAL={'k':(0,95,35,255),'b':(0,210,75,255),'d':(0,120,45,255),'w':(240,255,240,255),'p':(255,120,175,255),'e':(6,14,8,255),'s':(190,255,200,255)}
FR={
'arrow':["k","kk","kwk","kbbk","kbbbk","kbbbbk","kbebebk","kbebebbk","kpbbbpbbk","kbbbebbbbk","kbbbkkkkkk","kbbkbbk","kbk.kbbk","kk..kbbk",".....kbbk",".....kkk"],
'click':["k.....s","kk..s...s","kwk...s","kbbk","kbbbk","kbbbbk","kbbbbbk","kbkbkbbk","kpbbbpbbk","kbbeeebbbk","kbbbkkkkkk","kbbkbbk","kbk.kbbk","kk..kbbk",".....kbbk",".....kkk"],
'hand':["....kkk..kkk....","...kbbbkkbbbk...","...kbpbkkbpbk...",".kkkbbbkkbbbkkk.","kbbbkkkkkkkkbbbk","kbpbkbbbbbbkbpbk","kbbbkkkkkkkkbbbk",".kkbbbbbbbbbbkk.",".kbbbbppppbbbbk.","kbbbbppppppbbbbk","kbbbbppppppbbbbk","kbbbbbppppbbbbbk",".kbbbbbbbbbbbbk.","..kkbbbbbbbbkk..","....kkkkkkkk...."],
'text':["..bb...bb","...bb.bb","....bdb","..kkkdkkk","..kbbbbbk","..kkkbkkk","....kbk","....kbk","....kbk","....kbk","....kbk","....kbk","..kkkbkkk","..kbbbbbk","..kkkkkkk"],
'wait':["............wwww","..............w.",".............w..",".k......k...wwww",".kk....kk..www..","kbbk..kbbk..w...","kbbbkkbbbk.www..","kbbbbbbbbk","kbbbbbbbbk","kbkkbbkkbk","kpbbbbbbpk","kbbbbkbbbk",".kbbbbbbk","..kkkkkk"],
}
S=2
n=len(FR); sheet=Image.new('RGBA',(16*S*n+(n-1)*8,16*S),(0,0,0,0))
for i,(name,rows) in enumerate(FR.items()):
    im=Image.new('RGBA',(16,16),(0,0,0,0))
    for y,r in enumerate(rows):
        for x,c in enumerate(r):
            if c in PAL and x<16: im.putpixel((x,y),PAL[c])
    big=im.resize((32,32),Image.NEAREST); big.save(f'{out}/{name}.png'); sheet.paste(big,(i*40,0))
sheet.save(f'{out}/sheet.png')
pv=Image.new('RGBA',(sheet.width+16,sheet.height*2+24),(12,12,12,255)); pv.paste(sheet,(8,8),sheet)
lt=Image.new('RGBA',(sheet.width+16,sheet.height+8),(245,244,240,255)); pv.paste(lt,(0,sheet.height+16)); pv.paste(sheet,(8,sheet.height+16),sheet)
pv.resize((pv.width*5,pv.height*5),Image.NEAREST).save(sys.argv[2])

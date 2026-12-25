import glob, json, os, sys
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from PIL import Image
from marca import de_marca
import rotulos
pieza, cuadros, salida = sys.argv[1:4]
r = rotulos.Rotulos(de_marca(json.load(open(pieza, encoding='utf8'))), 24)
ims = []
for f in sorted(glob.glob(os.path.join(cuadros, 'c*.png'))):
    n = int(os.path.basename(f)[1:6])
    im = Image.open(f).convert('RGBA').resize((1080, 1920), Image.LANCZOS)
    c = r.cuadro(n)
    if c is not None:
        im.alpha_composite(c, (0, rotulos.Y0))
    ims.append(im.convert('RGB'))
cols = 5
w, h = 432, 768
hoja = Image.new('RGB', (cols * (w + 6), -(-len(ims) // cols) * (h + 6)), '#777')
for i, im in enumerate(ims):
    hoja.paste(im.resize((w, h), Image.LANCZOS), (i % cols * (w + 6), i // cols * (h + 6)))
    im.save(f'{salida}-{i:02d}.jpg', quality=88)
hoja.save(salida + '.jpg', quality=90)

"""A copy of a scan that says only what the page says, for the second reader.

A scan is filed under its date, place and people, and a picture can carry a title or caption inside it. Either would tell a second
reader the answer. This makes a copy under a plain name, outside the family folder, with what was written into the file left out."""
import os, shutil, struct, subprocess, tempfile, zlib
from pathlib import Path

PNG=b'\x89PNG\r\n\x1a\n'
SEEN=(b'IHDR',b'PLTE',b'IDAT',b'IEND',b'tRNS',b'gAMA',b'cHRM',b'sRGB',b'iCCP',b'pHYS',b'sBIT')  # What a PNG needs to look right.
# Draws each page of a PDF as a picture with what every Mac has, so its title, bookmarks and hidden text stay behind.
DRAW='''ObjC.import('Quartz');ObjC.import('AppKit');
function run(a){
  const d=$.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(a[0]));
  if(!d||d.isNil())throw new Error('not a PDF');
  const n=Number(d.pageCount),from=Number(a[2])||1,to=Number(a[3])||n;
  if(from>to||to>n||to-from>=60)return 'pages '+n;
  for(let i=from-1;i<to;i++){
    const p=d.pageAtIndex(i),r=p.boundsForBox($.kPDFDisplayBoxCropBox),turned=Number(p.rotation)%180!==0;
    const w=turned?r.size.height:r.size.width,h=turned?r.size.width:r.size.height,by=Math.min(4,4000/Math.max(w,h));
    const t=p.thumbnailOfSizeForBox($.NSMakeSize(w*by,h*by),$.kPDFDisplayBoxCropBox);
    const b=$.NSBitmapImageRep.imageRepWithData(t.TIFFRepresentation);
    if(!b.representationUsingTypeProperties($.NSBitmapImageFileTypePNG,$()).writeToFileAtomically(a[1]+'/page-'+(i+1)+'.png',true))throw new Error('not drawn');
  }
  return String(n);
}'''

def turn(exif):
    """Which way up a picture goes: the one thing in its details a reader needs."""
    try:
        at=exif.index(b'II*\0') if b'II*\0' in exif[:12] else exif.index(b'MM\0*')
        t,e=exif[at:],'<' if exif[at:at+2]==b'II' else '>'
        first,=struct.unpack_from(e+'I',t,4)
        for i in range(struct.unpack_from(e+'H',t,first)[0]):
            tag,_,_,v=struct.unpack_from(e+'HHIH',t,first+2+12*i)
            if tag==0x112 and 2<=v<=8:return v
    except (ValueError,struct.error):pass
    return 1

def upright(v):return b'MM\0*'+struct.pack('>IHHHIHHI',8,1,0x112,3,1,v,0,0)

def jpeg(b):
    out,i,way=[],2,1
    while True:
        if b[i]!=0xff:raise ValueError('not a JPEG')
        while b[i+1]==0xff:i+=1
        kind=b[i+1]
        if kind==0xda:break
        n,=struct.unpack_from('>H',b,i+2)
        part=b[i:i+2+n]
        if kind==0xe1 and part[4:8]==b'Exif':way=turn(part[10:])
        # Colour lives in APP0, APP2 and APP14. The other APP parts and the comment hold words.
        if not(0xe0<=kind<=0xef or kind==0xfe) or kind in (0xe0,0xee) or kind==0xe2 and part[4:15]==b'ICC_PROFILE':out.append(part)
        i+=2+n
    exif=b'Exif\0\0'+upright(way)
    end=b.rfind(b'\xff\xd9')
    return b'\xff\xd8'+(b'\xff\xe1'+struct.pack('>H',len(exif)+2)+exif if way>1 else b'')+b''.join(out)+b[i:end+2 if end>i else len(b)]

def png(b):
    out,i,way=[],8,1
    while i+8<=len(b):
        n,=struct.unpack_from('>I',b,i)
        kind=b[i+4:i+8]
        if kind==b'eXIf':way=turn(b[i+8:i+8+n])
        if kind in SEEN:out.append(b[i:i+12+n])
        i+=12+n
        if kind==b'IEND':break
    if way>1:
        body=b'eXIf'+upright(way)
        out.insert(1,struct.pack('>I',len(body)-4)+body+struct.pack('>I',zlib.crc32(body)))
    return PNG+b''.join(out)

def webp(b):
    out,i=[],12
    while i+8<=len(b):
        kind=b[i:i+4]
        n,=struct.unpack_from('<I',b,i+4)
        part=bytearray(b[i:i+8+n+n%2])
        if kind==b'VP8X':part[8]&=~0x0c
        if kind in (b'VP8X',b'VP8 ',b'VP8L',b'ALPH',b'ICCP',b'ANIM',b'ANMF'):out.append(bytes(part))
        i+=8+n+n%2
    body=b'WEBP'+b''.join(out)
    return b'RIFF'+struct.pack('<I',len(body))+body

def bare(b):
    """The picture alone, and the ending it should have. None when this kind of file has to be redrawn."""
    if b[:3]==b'\xff\xd8\xff':return jpeg(b),'.jpg'
    if b[:8]==PNG:return png(b),'.png'
    if b[:4]==b'RIFF' and b[8:12]==b'WEBP':return webp(b),'.webp'

def place(sha):return Path(tempfile.gettempdir()).resolve()/f'kin-reading-{os.getuid()}'/sha[:12]

def clear(sha):shutil.rmtree(place(sha),ignore_errors=True)

class TooMany(ValueError):pass

def copy(scan,sha,pages=(0,0)):
    """Copies for the reader, one for each page drawn. Raises ValueError when the file cannot be made plain, so nobody is shown it by mistake."""
    clear(sha)
    to=place(sha)
    to.mkdir(parents=True,mode=0o700)
    try:
        b=scan.read_bytes()
        if b[:5]==b'%PDF-':
            said=subprocess.run(['osascript','-l','JavaScript','-e',DRAW,str(scan),str(to),*map(str,pages)],check=True,capture_output=True,text=True,timeout=600).stdout
            if said.startswith('pages '):raise TooMany(said.split()[1])
            for f in to.glob('page-*.png'):f.write_bytes(png(f.read_bytes()))
        else:
            if not(done:=bare(b)):
                redrawn=to/'redrawn.png'
                subprocess.run(['sips','-s','format','png',str(scan),'--out',str(redrawn)],check=True,capture_output=True,timeout=300)
                done=bare(redrawn.read_bytes())
                redrawn.unlink()
            (to/('page-1'+done[1])).write_bytes(done[0])
        found=sorted(to.glob('page-*'),key=lambda f:int(f.stem[5:]))
        if not found:raise ValueError('nothing was drawn')
        return found
    except TooMany:
        clear(sha)
        raise
    except (OSError,subprocess.SubprocessError,ValueError,IndexError,struct.error,TypeError) as e:
        clear(sha)
        raise ValueError('it may be damaged, or of a kind this computer cannot draw') from e  # The error itself may name the scan.

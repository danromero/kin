"""The second reader's copy, made from invented files."""
import shutil, struct, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import blind

WORDS=b'Baptism of Ann Test'
def exif(way):return b'Exif\0\0'+b'II*\0'+struct.pack('<IHHHIHHI',8,1,0x112,3,1,way,0,0)+WORDS
def seg(kind,body):return bytes((0xff,kind))+struct.pack('>H',len(body)+2)+body

class Blind(unittest.TestCase):
    def test_a_jpeg_loses_its_words_and_stays_the_right_way_up(self):
        colour,scan=seg(0xe2,b'ICC_PROFILE\0colour'),seg(0xda,b'\1\1\0\0?\0')+b'pixels\xff\xd9'
        for way in (1,6):
            made,end=blind.bare(b'\xff\xd8'+seg(0xe1,exif(way))+seg(0xe1,b'http://ns.adobe.com/xap/1.0/\0'+WORDS)+colour+seg(0xed,WORDS)+seg(0xfe,WORDS)+scan+WORDS)
            self.assertEqual(end,'.jpg')
            self.assertNotIn(WORDS,made)
            self.assertTrue(made.endswith(colour+scan))
            self.assertEqual(blind.turn(made[12:]) if way>1 else 1,way)
    def test_a_webp_loses_its_words(self):
        part=lambda k,b:k+struct.pack('<I',len(b))+b+b'\0'*(len(b)%2)
        body=b'WEBP'+part(b'VP8X',b'\x0c'+b'\0'*9)+part(b'VP8 ',b'pixels')+part(b'EXIF',WORDS)+part(b'XMP ',WORDS)
        made,_=blind.bare(b'RIFF'+struct.pack('<I',len(body))+body)
        self.assertNotIn(WORDS,made)
        self.assertEqual((made[20],struct.unpack_from('<I',made,4)[0]),(0,len(made)-8))
    @unittest.skipUnless(shutil.which('osascript'),'needs a Mac')
    def test_every_page_of_a_pdf_is_drawn_without_its_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            scan=Path(tmp)/'baptism_ann-test.pdf'
            scan.write_bytes(b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Count 2/Kids[3 0 R 4 0 R]>>endobj\n'
                             b'3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 50]>>endobj\n4 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 50]>>endobj\n'
                             b'5 0 obj<</Title('+WORDS+b')>>endobj\ntrailer<</Root 1 0 R/Info 5 0 R>>\n%%EOF')
            self.addCleanup(blind.clear,'0'*64)
            made=blind.copy(scan,'0'*64)
            self.assertEqual([f.name for f in made],['page-1.png','page-2.png'])
            self.assertEqual([f.name for f in blind.copy(scan,'0'*64,(2,2))],['page-2.png'])
            with self.assertRaises(blind.TooMany):blind.copy(scan,'0'*64,(2,9))
            made=blind.copy(scan,'0'*64)
            for f in made:
                self.assertNotIn(WORDS,f.read_bytes())
                self.assertEqual(f.read_bytes()[:8],blind.PNG)

if __name__=='__main__':unittest.main()

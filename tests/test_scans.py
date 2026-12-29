import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from scans import cited_page,clean,documents,readings,spoken

class Scans(unittest.TestCase):
    def test_readings_belong_to_the_linked_scan(self):
        found=readings('# Top\n\n### [One](a.jpg)\n\nFirst `act`. See [b](b.jpg).\n\n[Source image](https://x.test) · 1\n\n### [Two](b.jpg)\n\nSecond.\n\n## Other\n\nNot this.\n')
        self.assertEqual(found,{'a.jpg':'First act. See b.','b.jpg':'Second.'})

    def test_words_are_labelled_for_what_they_are(self):
        self.assertEqual(spoken(dict(title='T',transcription='T')),([],''))
        self.assertEqual(spoken(dict(title='T',transcription='Words',translation='Mots',gap='Page 2 missing.')),
                         ([['Transcription','Words'],['Translation','Mots']],'Page 2 missing.'))
        self.assertEqual(spoken(dict(title='T',transcription='A summary',gap='Transferred source description or reading only. Consult it.')),
                         ([['Reading','A summary']],''))

    def test_page_and_title(self):
        self.assertEqual((cited_page('https://x.test/a.pdf#page=12'),cited_page('https://x.test/a.pdf'),cited_page(None)),(12,0,0))
        self.assertEqual(clean('Leaves in ~/Folder/Place/ and more'),'Leaves and more')

    def test_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);dest=root/'out';dest.mkdir();(root/'in put').mkdir()
            image,text=root/'in put'/'a b.jpg',root/'in put'/'c.txt'
            image.write_bytes(b'x');text.write_text('Saved words\n')
            (dest/'scans').mkdir();(dest/'scans'/'old.jpg').write_bytes(b'x')
            sources={'S1':dict(title='One',files=['h1'],url='https://x.test'),'S2':dict(title='Two',files=['h1'],transcription='Said'),
                     'S3':dict(title='Three',files=['h2'],url='javascript:alert(1)'),'S4':dict(title='Four',files=['gone'])}
            out=documents(sources,{'h1':image,'h2':text},dest,{},{'S1':[0,0,1,1]})
            self.assertEqual(out['S1'],dict(t='One',p=[dict(v='../in%20put/a%20b.jpg',f='../in%20put/a%20b.jpg',r=[['Transcription','Said']],a=[0,0,1,1])],u='https://x.test'))
            self.assertEqual(out['S2']['r'],[['Transcription','Said']]);self.assertNotIn('r',out['S2']['p'][0])
            self.assertEqual(out['S3'],dict(t='Three',p=[dict(x='Saved words')]));self.assertEqual(out['S4'],dict(t='Four'))
            self.assertFalse((dest/'scans'/'old.jpg').exists())
            newer=documents(sources,{'h1':image},dest,{'h1':'Old'},{},{'S1':'New'})
            self.assertEqual(newer['S1']['p'][0]['r'],[['Latest reading','New'],['Earlier reading','Old']])

if __name__=='__main__':unittest.main()

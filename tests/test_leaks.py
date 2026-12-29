"""The leak check, with an invented family folder."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import leaks

class Leaks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        for folder,x in (('people',dict(name='Ann Zyxwell',claims=[dict(field='birth_place',value='Quorvale, Eire'),dict(field='birth_date',value='1804-05-06')])),
                         ('records',dict(title='Page',names='Zyxwell',url='https://example.org/9876543',entries=[dict(name='Bo Trundlebeck')]))):
            (self.home/'kin'/folder).mkdir(parents=True)
            (self.home/'kin'/folder/'1.json').write_text(json.dumps(x))
        self.private=self.words()
    def words(self):
        with mock.patch.object(subprocess,'run',return_value=mock.Mock(stdout=str(self.home))):return leaks.family()
    def found(self,text):return leaks.look('x',text,self.private)
    def test_names_places_dates_and_numbers_are_found_however_they_are_written(self):
        for text in ('the ZYXWELL line','zyxwéll','def trundlebeck():','in Quorvale','ie/1804-05-06_x.jpg','film 9876543','bo_trundlebeck','test_ann-zyxwell','by Ann\nZyxwell'):
            self.assertTrue(self.found(text),text)
        self.assertEqual(self.found('Ann reads the register of 1804 on page 12'),[])
    def test_private_things_are_found_without_a_family_folder(self):
        for text in ('/Users/'+'someone/x','me@'+'mail.org','gh'+'p_'+'a'*20,'123-45-'+'6789'):self.assertTrue(leaks.look('x',text,({},{})),text)
        self.assertEqual(leaks.look('x','kin@localhost and noreply@anthropic.com',({},{})),[])
    def test_only_the_family_folder_can_let_a_word_through(self):
        (self.home/'leaks-allow.txt').write_text('Quorvale\n')
        self.private=self.words()
        self.assertFalse(self.found('in Quorvale'))
        self.assertTrue(self.found('the Zyxwell line'))
    def test_a_picture_nobody_expects_is_stopped(self):
        self.assertTrue(leaks.blob('docs/scan.png',b'\x89PNG\0',({},{})))
        self.assertFalse(leaks.blob('sample/baptism.png',b'\x89PNG\0',({},{})))
    def test_a_missing_family_folder_is_never_a_pass(self):
        self.home=self.home/'gone'
        with self.assertRaises(SystemExit):self.words()

if __name__=='__main__':unittest.main()

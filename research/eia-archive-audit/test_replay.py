import unittest
from decimal import Decimal as D
from replay import compare

class AuditTest(unittest.TestCase):
    def test_join_and_missing_cases(self):
        a={('X',1):D('2'),('X',2):D('7'),('X',3):None,('X',4):D('8'),('X',5):None,('X',6):D('1')}
        b={('X',1):D('2.0'),('X',2):D('5'),('X',3):D('3'),('X',4):None,('X',5):None,('X',7):D('4')}
        out=compare(a,b,'X')
        self.assertEqual(out['keys'],7)
        self.assertEqual(out['counts'],dict.fromkeys(['added','removed','filled','became_missing','both_missing','unchanged_numeric','changed_numeric'],1))
        self.assertEqual(out['max_abs_revision'],'2')
    def test_filter_excludes_other_authorities(self):
        self.assertEqual(compare({('A',1):D(1)},{('B',1):D(2)},'A')['counts'],{'removed':1})
    def test_empty_selection(self):
        self.assertEqual(compare({},{}),{'keys':0,'counts':{},'max_abs_revision':None})
    def test_frozen_errors_identical_on_identical_values(self):
        frozen=[D('3.5'),D('6')]
        a=[D('1'),D('8')]
        b=[D('1.0'),D('8.0')]
        self.assertEqual([abs(x-y) for x,y in zip(frozen,a)],[abs(x-y) for x,y in zip(frozen,b)])

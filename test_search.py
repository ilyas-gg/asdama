import unittest
from search import decide


class Decisions(unittest.TestCase):
    def test_outcomes(self):
        for scores, status, size in [
            ([], 'missing', 0), ([.3], 'missing', 0),
            ([.8,.65], 'found', 1), ([.65,.62,.60,.59], 'uncertain', 3),
            ([.51,.505,.50], 'missing', 0)
        ]:
            state, hits = decide([(s,str(i),i) for i,s in enumerate(scores)])
            self.assertEqual((state,len(hits)), (status,size))


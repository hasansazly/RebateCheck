"""Run each of the original eight sealed tests against its untouched tree."""
import unittest
from benchmarks.v040 import history

class PairedStudy(unittest.TestCase):
    pass

# Keep the original test names and assertions in the archive, not modified to
# accommodate a later application's file hashes.
def historical_test(name):
    def test(self):
        output = history.run('-m','unittest','-v','tests.test_20_paired.PairedStudy.'+name)
        self.assertIn('Ran 1 test',output)
        self.assertTrue(output.rstrip().endswith('OK'),output)
    return test

for name in ('test_frozen_challenge','test_development','test_release_scores','test_example',
             'test_locked','test_refuse_overwrite','test_outcomes_and_samples','test_result_integrity'):
    setattr(PairedStudy,name,historical_test(name))

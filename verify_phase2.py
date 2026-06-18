#!/usr/bin/env python3
"""
Verification script for Phase 2 systems of MendiCot.
Runs all tests in tests/test_phase2_suite.py and presents a formatted execution report.
"""
import sys
import unittest

def run_verification():
    print("=" * 60)
    print("           MENDICOT PHASE 2 SYSTEM VERIFICATION          ")
    print("=" * 60)
    
    # Import here to ensure it's on path and loadable
    from tests.test_phase2_suite import TestPhase2Suite
    
    suite = unittest.TestLoader().loadTestsFromTestCase(TestPhase2Suite)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("\n" + "=" * 60)
    print("                    VERIFICATION SUMMARY                  ")
    print("=" * 60)
    print(f"Total Tests Run: {result.testsRun}")
    print(f"Passed: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    
    if result.wasSuccessful():
        print("\n[SUCCESS] All Phase 2 systems verified successfully!")
        sys.exit(0)
    else:
        print("\n[FAILURE] Some Phase 2 system checks failed. Please inspect details above.")
        sys.exit(1)

if __name__ == '__main__':
    run_verification()

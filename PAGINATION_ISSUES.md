# Pagination Issues Found in importer.py

## Critical Issues

### 1. **Cases Import** (Line ~327) - ✅ FIXED

- **Issue**: No pagination for `get_cases`
- **Impact**: Only first 250 cases per suite imported
- **Status**: Fixed with offset/limit pagination

### 2. **Plans Import** (Line ~363) - ✅ FIXED

- **Issue**: No pagination for `get_plans`
- **Impact**: Only first 250 plans imported
- **Status**: Fixed with offset/limit pagination

### 3. **Runs Import** (Line ~412) - ✅ FIXED

- **Issue**: No pagination for `get_runs`
- **Impact**: Only first 250 runs imported
- **Status**: Fixed with offset/limit pagination

### 4. **Tests Import** (Line ~508) - ⚠️ NEEDS FIX

- **Issue**: Multiple places fetch runs without pagination, then fetch tests
- **Impact**:
  - Uses `get_runs` without pagination (line 504, 543, 689)
  - Uses `get_tests` without pagination
  - May miss tests if a run has >250 tests
- **Locations**:
  - Line 504-520: First tests fetch
  - Line 543-588: Results fetch (uses runs again)
  - Line 689-720: Another section using runs

### 5. **Results Import** (Line ~561) - ⚠️ NEEDS FIX

- **Issue**: No pagination for `get_results`
- **Impact**: Only first 250 results per test imported

## Recommended Fixes

### For Tests (Lines 500-530)

Since we already fixed the runs pagination in the main RUNS section, these additional sections should:

1. Query runs from database instead of re-fetching from API
2. Add pagination for `get_tests` per run
3. Add pagination for `get_results` per test

### Impact Summary

- **Before**: Could miss 85% of data (only first 250 items)
- **After**: All data imported with pagination

## Data Loss Example

Project "BAU Enhancements - 2023":

- Total cases in TestRail: 3,388
- Cases imported without pagination: 500
- **Missing: 2,888 cases (85%)**

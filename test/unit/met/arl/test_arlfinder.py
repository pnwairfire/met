"""Unit tests for bluesky.arlfinder"""

__author__ = "Joel Dubowy"
__copyright__ = "Copyright 2016, AirFire, PNW, USFS"

import copy
import datetime
import tempfile
import io # for monkeypatching
import os

from pytest import raises

from pyairfire import io as p_io # for monkeypatching

from met.arl import arlfinder

##
## Tests for ArlFinder
##

INDEX_CONTENTS = {
    '2015110200': """filename,start,end,interval
/storage/NWRMC/4km/2015110200/wrfout_d3.2015110100.f24-35_12hr02.arl,2015-11-02 00:00:00,2015-11-02 11:00:00,12
/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f12-23_12hr01.arl,2015-11-02 12:00:00,2015-11-02 23:00:00,12
/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f24-35_12hr02.arl,2015-11-03 00:00:00,2015-11-03 11:00:00,12
/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f36-47_12hr03.arl,2015-11-03 12:00:00,2015-11-03 23:00:00,12
/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f48-59_12hr04.arl,2015-11-04 00:00:00,2015-11-04 11:00:00,12
/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f60-71_12hr05.arl,2015-11-04 12:00:00,2015-11-04 23:00:00,12
/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f72-83_12hr06.arl,2015-11-05 00:00:00,2015-11-05 11:00:00,12
""",
    '2015110300': """filename,start,end,interval
/storage/NWRMC/4km/2015110300/wrfout_d3.2015110200.f24-35_12hr02.arl,2015-11-03 00:00:00,2015-11-03 11:00:00,12
/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f12-23_12hr01.arl,2015-11-03 12:00:00,2015-11-03 23:00:00,12
/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f24-35_12hr02.arl,2015-11-04 00:00:00,2015-11-04 11:00:00,12
/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f36-47_12hr03.arl,2015-11-04 12:00:00,2015-11-04 23:00:00,12
/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f48-59_12hr04.arl,2015-11-05 00:00:00,2015-11-05 11:00:00,12
/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f60-71_12hr05.arl,2015-11-05 12:00:00,2015-11-05 23:00:00,12
/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f72-83_12hr06.arl,2015-11-06 00:00:00,2015-11-06 11:00:00,12
"""
}

class TestARLFinderSettingAcceptedForecastsFromConfig(object):

    def test_not_defined(self):
        arl_finder = arlfinder.ArlFinder(tempfile.mkdtemp())
        assert arl_finder._accepted_forecasts == None

    def test_invalid_values(self):
        accepted_forecasts = ["sdfsdf", 1]
        with raises(ValueError) as e_info:
            arlfinder.ArlFinder(tempfile.mkdtemp(),
                accepted_forecasts=accepted_forecasts)
        assert e_info.value.args[0] == "Invalid datetime format 'sdfsdf'"

    def test_mixed_formats(self):
        accepted_forecasts = [
            "2019-07-01",
            "2019-07-01T12Z",
            "20190701T18Z",
            datetime.date(2019, 7, 2),
            datetime.datetime(2019, 7, 2, 6),
            "2019-07-03T00",
            "20190703T06",
            "2019-07-03 18Z",
            "2019-07-04T00:00:00",
            "2019-07-04T03:00:00"
        ]
        arl_finder = arlfinder.ArlFinder(tempfile.mkdtemp(),
            accepted_forecasts=accepted_forecasts)
        assert arl_finder._accepted_forecasts == [
            datetime.datetime(2019, 7, 1),
            datetime.datetime(2019, 7, 1, 12),
            datetime.datetime(2019, 7, 1, 18),
            datetime.datetime(2019, 7, 2),
            datetime.datetime(2019, 7, 2, 6),
            datetime.datetime(2019, 7, 3, 0),
            datetime.datetime(2019, 7, 3, 6),
            datetime.datetime(2019, 7, 3, 18),
            datetime.datetime(2019, 7, 4),
            datetime.datetime(2019, 7, 4, 3)
        ]


class TestARLFinderCreateDateMatcher(object):

    def setup_method(self):
        self.arl_finder = arlfinder.ArlFinder(tempfile.mkdtemp())

    def test_no_config(self):
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        m = self.arl_finder._create_date_matcher(s,e)
        assert m.pattern == '.*(20141228|20141229|20141230|20141231|20150101|20150102|20150103|20150104)'

    def test_with_custom_max_days_out(self):
        self.arl_finder._max_days_out = 1
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        m = self.arl_finder._create_date_matcher(s,e)
        assert m.pattern == '.*(20141231|20150101|20150102|20150103|20150104)'

    def test_with_accepted_forecasts_all_within_time_window(self):
        self.arl_finder._accepted_forecasts = [
            datetime.datetime(2015, 1, 2),
            datetime.datetime(2015, 1, 2, 12)
        ]
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        m = self.arl_finder._create_date_matcher(s,e)
        assert m.pattern == '.*(2015010200|2015010212)'

    def test_with_accepted_forecasts_within_and_outside_time_window(self):
        self.arl_finder._accepted_forecasts = [
            datetime.datetime(2015, 1, 2),
            datetime.datetime(2015, 1, 2, 12),
            datetime.datetime(2015, 1, 5, 12)  # <-- after time window
        ]
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        m = self.arl_finder._create_date_matcher(s,e)
        assert m.pattern == '.*(2015010200|2015010212)'

        self.arl_finder._accepted_forecasts = [
            datetime.datetime(2014, 12, 20), # <-- well before time window
            datetime.datetime(2015, 1, 1), # <-- before time window, but within default  DEFAULT_MAX_DAYS_OUT = 4
            datetime.datetime(2015, 1, 2),
            datetime.datetime(2015, 1, 2, 12)
        ]
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        m = self.arl_finder._create_date_matcher(s,e)
        assert m.pattern == '.*(2015010100|2015010200|2015010212)'

        self.arl_finder._max_days_out = 0
        self.arl_finder._accepted_forecasts = [
            datetime.datetime(2014, 12, 20), # <-- well before time window
            datetime.datetime(2015, 1, 1), # <-- before time window and now excluded, with max_days_out = 0
            datetime.datetime(2015, 1, 2),
            datetime.datetime(2015, 1, 2, 12)
        ]
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        m = self.arl_finder._create_date_matcher(s,e)
        assert m.pattern == '.*(2015010200|2015010212)'

    def test_with_accepted_forecasts_all_outside_time_window(self):
        self.arl_finder._accepted_forecasts = [
            datetime.datetime(2015, 1, 6),
            datetime.datetime(2015, 1, 6, 12),
            datetime.datetime(2015, 1, 7, 12)  # <-- outside of time window
        ]
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        with raises(ValueError) as e_info:
            self.arl_finder._create_date_matcher(s,e)
        assert e_info.value.args[0] == self.arl_finder.ACCEPTED_FORECASTS_OUTSIDE_TIME_WINDOW_ERROR_MSG

    # Note: test cases with start defined but not end, and vice versa, are
    #   not included because _create_date_matcher will always have either
    #   both start and end define or neither

    def test_no_start_or_end_with_accepted_forecasts(self):
        self.arl_finder._accepted_forecasts = [
            datetime.datetime(2015, 1, 2),
            datetime.datetime(2015, 1, 2, 12)
        ]
        m = self.arl_finder._create_date_matcher(None, None)
        assert m.pattern == '.*(2015010200|2015010212)'

    def test_no_start_or_end_and_no_accepted_forecasts(self):
        m = self.arl_finder._create_date_matcher(None, None)
        assert m.pattern == '.*(\d{10})'

class TestARLFinderParseIndexFiles(object):
    """Unit test for _parse_index_files and _parse_index_file"""

    def setup_method(self):
        self.arl_finder = arlfinder.ArlFinder(tempfile.mkdtemp())

    # TODO: somehow test _find_index_files, monkeypatching os.walk, etc.
    #   appropriately

    def test_parse_index_files(self, monkeypatch):
        # _parse_index_files simply concatenates the lists returned by
        # _parse_index_file
        monkeypatch.setattr(self.arl_finder, '_parse_index_file',
            lambda i: [i+'a', i+'b'])
        expected = ['aa', 'ab', 'ba', 'bb']
        assert expected == self.arl_finder._parse_index_files(['a','b'])

    def test_parse_index_file(self, monkeypatch):
        monkeypatch.setattr(p_io.Stream, "_open_file",
            lambda s: io.StringIO(INDEX_CONTENTS['2015110200']))
        monkeypatch.setattr(self.arl_finder, "_get_file_pathname",
            lambda i, n: n)
        expected = [
            {
                'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110100.f24-35_12hr02.arl',
                'first_hour': datetime.datetime(2015,11,2,0,0,0),
                'last_hour': datetime.datetime(2015,11,2,11,0,0)
            },
            {
                'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f12-23_12hr01.arl',
                'first_hour': datetime.datetime(2015,11,2,12,0,0),
                'last_hour': datetime.datetime(2015,11,2,23,0,0)
            },
            {
                'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f24-35_12hr02.arl',
                'first_hour': datetime.datetime(2015,11,3,0,0,0),
                'last_hour': datetime.datetime(2015,11,3,11,0,0)
            },
            {
                'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f36-47_12hr03.arl',
                'first_hour': datetime.datetime(2015,11,3,12,0,0),
                'last_hour': datetime.datetime(2015,11,3,23,0,0)
            },
            {
                'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f48-59_12hr04.arl',
                'first_hour': datetime.datetime(2015,11,4,0,0,0),
                'last_hour': datetime.datetime(2015,11,4,11,0,0)
            },
            {
                'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f60-71_12hr05.arl',
                'first_hour': datetime.datetime(2015,11,4,12,0,0),
                'last_hour': datetime.datetime(2015,11,4,23,0,0)
            },
            {
                'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f72-83_12hr06.arl',
                'first_hour': datetime.datetime(2015,11,5,0,0,0),
                'last_hour': datetime.datetime(2015,11,5,11,0,0)
            }
        ]
        assert expected == self.arl_finder._parse_index_file('foo')


# TODO: test _get_file_pathnam, monkeypatching os.path.abspath,
#    os.path.isfile, etc. appropriately


class TestARLFinderPruneAndSort(object):

    def setup_method(self):
        self.arl_finder = arlfinder.ArlFinder(tempfile.mkdtemp())

    ##
    ## Pruning and Sorting
    ##

    def test_case_1(self):
        """Tests cases where met data is 24 hr predictions over
        two 12-hr files every 12 hours.
        """
        arl_files = [
            # 2015-1-1 00Z - 12 hours
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,11,0,0)
            },
            {
                'file': '2015010100/b',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            # 2015-1-1 12Z - 12 hours
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010112/b',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            # 2015-1-2 00Z - 12 hours
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010200/b',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            # 2015-1-2 12Z - 12 hours
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            }
        ]
        expected = [
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,11,0,0)
            },
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            }
        ]
        assert expected == self.arl_finder._prune_and_sort(arl_files,
            datetime.datetime(2014,12,1,1,0,0), datetime.datetime(2015,1,4,23,0,0))
        assert expected == self.arl_finder._prune_and_sort(arl_files,
            datetime.datetime(2015,1,1,5,0,0), datetime.datetime(2015,1,3,4,0,0))

        expected = [
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            }
        ]
        assert expected == self.arl_finder._prune_and_sort(arl_files,
            datetime.datetime(2015,1,2,2,0,0), datetime.datetime(2015,1,2,4,0,0))

    def test_case_2(self):
        """Tests cases where met data is 48 hr predictions over
        two 24-hr files every 12 hours.
        """
        arl_files = [
            # 2015-1-1 00Z - 48 hours over two files
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010100/b',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            # 2015-1-1 12Z - 48 hours over two files
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010112/b',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            },
            # 2015-1-2 00Z - 48 hours over two files
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010200/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,23,0,0)
            },
            # 2015-1-2 12Z - 48 hours over two files
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,12,0,0),
                'last_hour': datetime.datetime(2015,1,4,11,0,0)
            }
        ]

        expected = [
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            },
            {
                'file': '2015010200/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,23,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,12,0,0),
                'last_hour': datetime.datetime(2015,1,4,11,0,0)
            }
        ]
        assert expected == self.arl_finder._prune_and_sort(arl_files,
            datetime.datetime(2014,12,1,1,0,0), datetime.datetime(2015,1,4,23,0,0))
        assert expected == self.arl_finder._prune_and_sort(arl_files,
            datetime.datetime(2015,1,1,5,0,0), datetime.datetime(2015,1,4,4,0,0))
        assert expected == self.arl_finder._prune_and_sort(arl_files, None, None)

        expected = [
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            }
        ]
        assert expected == self.arl_finder._prune_and_sort(arl_files,
            datetime.datetime(2015,1,2,2,0,0), datetime.datetime(2015,1,2,4,0,0))

    # Note: removed test for _determine_files_per_hour
    # Note: removed test for _determine_file_time_windows


class TestARLFinderWindowDetermination(object):
    """Contains higher level tests, starting with parsed file data
    and ending with file time window assignments
    """

    def setup_method(self):
        self.arl_finder = arlfinder.ArlFinder(tempfile.mkdtemp())

    ##
    ## Tests cases where met data is
    ##    24 hr predictions over two 12-hr files every 12 hours.
    ##

    ARL_FILES_24_HR_OVER_12_HR_FILES_EVERY_12_HRS = [
        # 2015-1-1 00Z - 12 hours
        {
            'file': '2015010100/a',
            'first_hour': datetime.datetime(2015,1,1,0,0,0),
            'last_hour': datetime.datetime(2015,1,1,11,0,0)
        },
        {
            'file': '2015010100/b',
            'first_hour': datetime.datetime(2015,1,1,12,0,0),
            'last_hour': datetime.datetime(2015,1,1,23,0,0)
        },
        # 2015-1-1 12Z - 12 hours
        {
            'file': '2015010112/a',
            'first_hour': datetime.datetime(2015,1,1,12,0,0),
            'last_hour': datetime.datetime(2015,1,1,23,0,0)
        },
        {
            'file': '2015010112/b',
            'first_hour': datetime.datetime(2015,1,2,0,0,0),
            'last_hour': datetime.datetime(2015,1,2,11,0,0)
        },
        # 2015-1-2 00Z - 12 hours
        {
            'file': '2015010200/a',
            'first_hour': datetime.datetime(2015,1,2,0,0,0),
            'last_hour': datetime.datetime(2015,1,2,11,0,0)
        },
        {
            'file': '2015010200/b',
            'first_hour': datetime.datetime(2015,1,2,12,0,0),
            'last_hour': datetime.datetime(2015,1,2,23,0,0)
        },
        # 2015-1-2 12Z - 12 hours
        {
            'file': '2015010212/a',
            'first_hour': datetime.datetime(2015,1,2,12,0,0),
            'last_hour': datetime.datetime(2015,1,2,23,0,0)
        },
        {
            'file': '2015010212/b',
            'first_hour': datetime.datetime(2015,1,3,0,0,0),
            'last_hour': datetime.datetime(2015,1,3,11,0,0)
        }
    ]

    def test_no_overlap_larger_time_window(self):
        arl_files = copy.deepcopy(self.ARL_FILES_24_HR_OVER_12_HR_FILES_EVERY_12_HRS)

        expected = [
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,11,0,0)
            },
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            }
        ]
        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2014,12,31,0,0,0), datetime.datetime(2015,1,3,23,0,0)))
        assert expected == actual
        assert expected == self.arl_finder._prune_and_sort(arl_files, None, None)

    def test_no_overlap_larger_time_window_fewer_arl_files(self):
        arl_files = copy.deepcopy(self.ARL_FILES_24_HR_OVER_12_HR_FILES_EVERY_12_HRS)

        # fewer_arl_files True/False should be the same here as previous test
        expected = [
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,11,0,0)
            },
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            }
        ]
        self.arl_finder._fewer_arl_files = True
        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2014,12,31,0,0,0), datetime.datetime(2015,1,3,23,0,0)))
        assert expected == actual
        assert expected == self.arl_finder._prune_and_sort(arl_files, None, None)

    def test_no_overlap_restricted_time_window(self):
        arl_files = copy.deepcopy(self.ARL_FILES_24_HR_OVER_12_HR_FILES_EVERY_12_HRS)

        expected = [
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,19,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,15,0,0)
            }
        ]
        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2015,1,1,19,0,0), datetime.datetime(2015,1,2,15,0,0)))
        assert expected == actual

    def test_no_overlap_restricted_time_window_fewer_arl_files(self):
        self.arl_finder._fewer_arl_files = True

        arl_files = copy.deepcopy(self.ARL_FILES_24_HR_OVER_12_HR_FILES_EVERY_12_HRS)

        # fewer_arl_files True/False should be the same here as previous test
        expected = [
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,19,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,15,0,0)
            }
        ]

        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2015,1,1,19,0,0), datetime.datetime(2015,1,2,15,0,0)))
        assert expected == actual

        ## With 'fewer_arl_files' option set to True



    ##
    ## Tests cases where met data is
    ##    48-hr predictions over two 24-hr files every 12 hours.
    ##

    ARL_FILES_48_HR_OVER_24_HR_FILES_EVERY_12_HRS = [
        # 2015-1-1 00Z - 48 hours over two files
        {
            'file': '2015010100/a',
            'first_hour': datetime.datetime(2015,1,1,0,0,0),
            'last_hour': datetime.datetime(2015,1,1,23,0,0)
        },
        {
            'file': '2015010100/b',
            'first_hour': datetime.datetime(2015,1,2,0,0,0),
            'last_hour': datetime.datetime(2015,1,2,23,0,0)
        },
        # 2015-1-1 12Z - 48 hours over two files
        {
            'file': '2015010112/a',
            'first_hour': datetime.datetime(2015,1,1,12,0,0),
            'last_hour': datetime.datetime(2015,1,2,11,0,0)
        },
        {
            'file': '2015010112/b',
            'first_hour': datetime.datetime(2015,1,2,12,0,0),
            'last_hour': datetime.datetime(2015,1,3,11,0,0)
        },
        # 2015-1-2 00Z - 48 hours over two files
        {
            'file': '2015010200/a',
            'first_hour': datetime.datetime(2015,1,2,0,0,0),
            'last_hour': datetime.datetime(2015,1,2,23,0,0)
        },
        {
            'file': '2015010200/b',
            'first_hour': datetime.datetime(2015,1,3,0,0,0),
            'last_hour': datetime.datetime(2015,1,3,23,0,0)
        },
        # 2015-1-2 12Z - 48 hours over two files
        {
            'file': '2015010212/a',
            'first_hour': datetime.datetime(2015,1,2,12,0,0),
            'last_hour': datetime.datetime(2015,1,3,11,0,0)
        },
        {
            'file': '2015010212/b',
            'first_hour': datetime.datetime(2015,1,3,12,0,0),
            'last_hour': datetime.datetime(2015,1,4,11,0,0)
        }
    ]

    def test_overlapping_larger_time_window(self):
        arl_files = copy.deepcopy(self.ARL_FILES_48_HR_OVER_24_HR_FILES_EVERY_12_HRS)

        expected = [
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,11,0,0)
            },
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,12,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010200/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,12,0,0),
                'last_hour': datetime.datetime(2015,1,4,11,0,0)
            }
        ]
        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2014,12,31,0,0,0), datetime.datetime(2015,1,4,23,0,0)))
        assert expected == actual


    def test_fewer_files_prefers_newer_hours_only_when_both_files_needed(self):
        self.arl_finder._fewer_arl_files = True
        start = datetime.datetime(2020, 11, 16, 1)
        hour = datetime.timedelta(hours=1)
        files = [
            {'file': 'old', 'first_hour': start, 'last_hour': start + 35 * hour},
            {'file': 'new', 'first_hour': start + 24 * hour, 'last_hour': start + 59 * hour}
        ]
        assign = self.arl_finder._determine_files_per_hour
        assert assign(files, start, start + 35 * hour) == {
            start + i * hour: 'old' for i in range(36)
        }
        assert assign(files, start, start + 46 * hour) == {
            start + i * hour: 'old' if i < 24 else 'new' for i in range(47)
        }

    def test_overlapping_larger_time_window_fewer_files(self):
        self.arl_finder._fewer_arl_files = True

        arl_files = copy.deepcopy(self.ARL_FILES_48_HR_OVER_24_HR_FILES_EVERY_12_HRS)

        expected = [
            {
                'file': '2015010100/a',
                'first_hour': datetime.datetime(2015,1,1,0,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,23,0,0)
            },
            {
                'file': '2015010200/b',
                'first_hour': datetime.datetime(2015,1,3,0,0,0),
                'last_hour': datetime.datetime(2015,1,3,11,0,0)
            },
            {
                'file': '2015010212/b',
                'first_hour': datetime.datetime(2015,1,3,12,0,0),
                'last_hour': datetime.datetime(2015,1,4,11,0,0)
            }
        ]
        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2014,12,31,0,0,0), datetime.datetime(2015,1,4,23,0,0)))
        assert expected == actual

    def test_overlapping_restricted_time_window(self):
        arl_files = copy.deepcopy(self.ARL_FILES_48_HR_OVER_24_HR_FILES_EVERY_12_HRS)

        expected = [
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,19,0,0),
                'last_hour': datetime.datetime(2015,1,1,23,0,0)
            },
            {
                'file': '2015010200/a',
                'first_hour': datetime.datetime(2015,1,2,0,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,15,0,0)
            }
        ]
        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2015,1,1,19,0,0), datetime.datetime(2015,1,2,15,0,0)))
        assert expected == actual

    def test_overlapping_restricted_time_window_fewer_files(self):
        self.arl_finder._fewer_arl_files = True

        arl_files = copy.deepcopy(self.ARL_FILES_48_HR_OVER_24_HR_FILES_EVERY_12_HRS)

        expected = [
            {
                'file': '2015010112/a',
                'first_hour': datetime.datetime(2015,1,1,19,0,0),
                'last_hour': datetime.datetime(2015,1,2,11,0,0)
            },
            {
                'file': '2015010212/a',
                'first_hour': datetime.datetime(2015,1,2,12,0,0),
                'last_hour': datetime.datetime(2015,1,2,15,0,0)
            },
        ]
        actual = self.arl_finder._determine_file_time_windows(
            self.arl_finder._determine_files_per_hour(arl_files,
            datetime.datetime(2015,1,1,19,0,0), datetime.datetime(2015,1,2,15,0,0)))
        assert expected == actual



class TestARLFinderFind(object):

    def _create_index_csv(self, date_str):
        forecast_dir = os.path.join(self.root_dir, date_str)
        os.makedirs(forecast_dir)
        with open(os.path.join(forecast_dir, 'arl12hrindex.csv'), 'w') as f:
            f.write(INDEX_CONTENTS[date_str])

    def setup_method(self):
        self.root_dir = tempfile.mkdtemp()
        self._create_index_csv('2015110200')
        self._create_index_csv('2015110300')

    def test_no_start_or_end(self):
        arl_finder = arlfinder.ArlFinder(self.root_dir)

        with raises(ValueError) as e_info:
            arl_finder.find(None, datetime.datetime(2015,1,5))
        assert e_info.value.args[0] == arl_finder.START_AND_END_REQUIRED

        with raises(ValueError) as e_info:
            arl_finder.find(datetime.datetime(2015,1,2), None)
        assert e_info.value.args[0] == arl_finder.START_AND_END_REQUIRED

        with raises(ValueError) as e_info:
            arl_finder.find(None, None)
        assert e_info.value.args[0] == arl_finder.START_AND_END_REQUIRED

    def test_no_config_no_matches(self, monkeypatch):
        monkeypatch.setattr(os.path, "isfile",
            lambda name: True)
        s = datetime.datetime(2015, 1, 1, 14)
        e = datetime.datetime(2015, 1, 4, 2)
        r = arlfinder.ArlFinder(self.root_dir).find(s, e)
        expected = {'files': []}
        assert r == expected

    def test_no_config_w_matches(self, monkeypatch):
        monkeypatch.setattr(os.path, "isfile",
            lambda name: True)
        s = datetime.datetime(2015, 11, 1, 14)
        e = datetime.datetime(2015, 11, 4, 2)
        actual = arlfinder.ArlFinder(self.root_dir).find(s, e)
        expected = {
            'files': [
                {
                    'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110100.f24-35_12hr02.arl',
                    'first_hour': '2015-11-02T00:00:00',
                    'last_hour': '2015-11-02T11:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f12-23_12hr01.arl',
                    'first_hour': '2015-11-02T12:00:00',
                    'last_hour': '2015-11-02T23:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110300/wrfout_d3.2015110200.f24-35_12hr02.arl',
                    'first_hour': '2015-11-03T00:00:00',
                    'last_hour': '2015-11-03T11:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f12-23_12hr01.arl',
                    'first_hour': '2015-11-03T12:00:00',
                    'last_hour': '2015-11-03T23:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f24-35_12hr02.arl',
                    'first_hour': '2015-11-04T00:00:00',
                    'last_hour': '2015-11-04T02:00:00'
                }
            ]
        }
        assert actual == expected


    def test_with_accepted_forecasts_w_match_20151102(self, monkeypatch):
        monkeypatch.setattr(os.path, "isfile",
            lambda name: True)
        s = datetime.datetime(2015, 11, 1, 14)
        e = datetime.datetime(2015, 11, 4, 2)
        arl_finder = arlfinder.ArlFinder(self.root_dir,
            accepted_forecasts=['2015110100', '2015110200'])
        actual = arl_finder.find(s, e)
        expected = {
            'files': [
                {
                    'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110100.f24-35_12hr02.arl',
                    'first_hour': '2015-11-02T00:00:00',
                    'last_hour': '2015-11-02T11:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f12-23_12hr01.arl',
                    'first_hour': '2015-11-02T12:00:00',
                    'last_hour': '2015-11-02T23:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f24-35_12hr02.arl',
                    'first_hour': '2015-11-03T00:00:00',
                    'last_hour': '2015-11-03T11:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f36-47_12hr03.arl',
                    'first_hour': '2015-11-03T12:00:00',
                    'last_hour': '2015-11-03T23:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110200/wrfout_d3.2015110200.f48-59_12hr04.arl',
                    'first_hour': '2015-11-04T00:00:00',
                    'last_hour': '2015-11-04T02:00:00'
                }
            ]
        }
        assert actual == expected

    def test_with_accepted_forecasts_w_match_20151103(self, monkeypatch):
        monkeypatch.setattr(os.path, "isfile",
            lambda name: True)
        s = datetime.datetime(2015, 11, 1, 14)
        e = datetime.datetime(2015, 11, 4, 2)
        arl_finder = arlfinder.ArlFinder(self.root_dir,
            accepted_forecasts=['2015110300'])
        actual = arl_finder.find(s, e)
        expected = {
            'files': [
                {
                    'file': '/storage/NWRMC/4km/2015110300/wrfout_d3.2015110200.f24-35_12hr02.arl',
                    'first_hour': '2015-11-03T00:00:00',
                    'last_hour': '2015-11-03T11:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f12-23_12hr01.arl',
                    'first_hour': '2015-11-03T12:00:00',
                    'last_hour': '2015-11-03T23:00:00'
                },
                {
                    'file': '/storage/NWRMC/4km/2015110300/wrfout_d3.2015110300.f24-35_12hr02.arl',
                    'first_hour': '2015-11-04T00:00:00',
                    'last_hour': '2015-11-04T02:00:00'
                }
            ]
        }
        assert actual == expected

    def test_with_accepted_forecasts_no_match(self, monkeypatch):
        monkeypatch.setattr(os.path, "isfile",
            lambda name: True)
        s = datetime.datetime(2015, 11, 1, 14)
        e = datetime.datetime(2015, 11, 4, 2)
        arl_finder = arlfinder.ArlFinder(self.root_dir,
            accepted_forecasts=['2015110400'])
        actual = arl_finder.find(s, e)
        expected = {'files': []}
        assert actual == expected

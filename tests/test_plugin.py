import sys

import pytest

pytest_plugins = ["pytester"]


def test_cli_default_mode(testdir):
    testdir.makepyfile("""
        import asyncio
        import looptime
        import pytest

        @pytest.mark.asyncio
        async def test_normal():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert not event_loop.looptime_on

        @pytest.mark.asyncio
        @pytest.mark.looptime
        async def test_marked():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert event_loop.looptime_on
            assert event_loop.time() == 0

        @pytest.mark.asyncio
        @pytest.mark.looptime(start=123)
        async def test_configured():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert event_loop.looptime_on
            assert event_loop.time() == 123

        @pytest.mark.asyncio
        @pytest.mark.looptime(False)
        async def test_disabled():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert not event_loop.looptime_on
    """)
    result = testdir.runpytest()
    result.assert_outcomes(passed=4)


def test_cli_option_enabled(testdir):
    testdir.makepyfile("""
        import asyncio
        import looptime
        import pytest

        @pytest.mark.asyncio
        async def test_normal():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert event_loop.looptime_on
            assert event_loop.time() == 0

        @pytest.mark.asyncio
        @pytest.mark.looptime
        async def test_marked():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert event_loop.looptime_on
            assert event_loop.time() == 0

        @pytest.mark.asyncio
        @pytest.mark.looptime(start=123)
        async def test_configured():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert event_loop.looptime_on
            assert event_loop.time() == 123

        @pytest.mark.asyncio
        @pytest.mark.looptime(False)
        async def test_disabled():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert not event_loop.looptime_on
    """)
    result = testdir.runpytest("--looptime")
    result.assert_outcomes(passed=4)


def test_cli_option_disabled(testdir):
    testdir.makepyfile("""
        import asyncio
        import looptime
        import pytest

        @pytest.mark.asyncio
        async def test_normal():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert not event_loop.looptime_on

        @pytest.mark.asyncio
        @pytest.mark.looptime
        async def test_marked():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert not event_loop.looptime_on

        @pytest.mark.asyncio
        @pytest.mark.looptime(start=123)
        async def test_configured():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert not event_loop.looptime_on

        @pytest.mark.asyncio
        @pytest.mark.looptime(False)
        async def test_disabled():
            event_loop = asyncio.get_running_loop()
            assert isinstance(event_loop, looptime.LoopTimeEventLoop)
            assert not event_loop.looptime_on
    """)
    result = testdir.runpytest("--no-looptime")
    result.assert_outcomes(passed=4)


def test_fixture_chronometer(testdir):
    testdir.makepyfile("""
        import time
        import pytest

        @pytest.mark.asyncio
        async def test_me(chronometer):
            with chronometer:
                time.sleep(0.1)
            assert 0.1 <= chronometer.seconds < 0.2
    """)
    result = testdir.runpytest()
    result.assert_outcomes(passed=1)


def test_fixture_timeloop(testdir):
    testdir.makepyfile("""
        import time
        import pytest

        @pytest.mark.asyncio
        @pytest.mark.looptime(start=123)
        async def test_me(looptime):
            assert looptime == 123
    """)
    result = testdir.runpytest()
    result.assert_outcomes(passed=1)


# Relevant only for Python 3.12-3.13. In 3.14+, it raises a RuntimeError explicitly.
def test_sync_test_does_not_fail_on_loop_warnings_in_strict_mode(pytester):
    pytester.makepyprojecttoml("""
        [tool.pytest.ini_options]
        asyncio_default_fixture_loop_scope = "function"
        filterwarnings = ["error"]
    """)
    pytester.makepyfile("""
        import pytest

        @pytest.mark.looptime(True)
        def test_me():
            pass
    """)
    # Subprocess runner is critical: we need a clean state of the main thread without an event loop.
    # Inline runner inherits the event loop created in the this (original) pytest process,
    # so it does not go to the if-branch with that warning and reuses the pre-created event loop.
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)


def test_sync_test_without_looptime_does_not_auto_create_an_event_loop(pytester):
    pytester.makepyfile("""
        import pytest

        @pytest.mark.looptime(False)
        def test_me(event_loop_policy):
            assert event_loop_policy._local._loop is None
    """)
    # Subprocess runner is critical: we need a clean state of the main thread without an event loop.
    # Inline runner inherits the event loop created in the this (original) pytest process,
    # so it does not go to the if-branch with that warning and reuses the pre-created event loop.
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)


# We do auto-create ONLY to align with the default behaviour of Python, we do not introduce our own.
# Python 3.12-3.13 does auto-create the event loop, so we need to have it patched, so we create it.
# Python 3.14+ explicitly prohibits implicit auto-creation, so do we.
@pytest.mark.skipif(sys.version_info >= (3, 14), reason="explicitly prohibited in Python 3.14+")
def test_sync_test_with_looptime_does_auto_create_an_event_loop_in_py312_313(pytester):
    pytester.makepyfile("""
        import pytest

        @pytest.mark.looptime(True)
        def test_me(event_loop_policy):
            assert event_loop_policy._local._loop is not None
    """)
    # Subprocess runner is critical: we need a clean state of the main thread without an event loop.
    # Inline runner inherits the event loop created in the this (original) pytest process,
    # so it does not go to the if-branch with that warning and reuses the pre-created event loop.
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)


def test_shared_loop_start_none_vs_zero(pytester):
    pytester.makepyprojecttoml("""
        [tool.pytest.ini_options]
        asyncio_default_fixture_loop_scope = "function"
    """)
    pytester.makepyfile("""
        import asyncio
        import pytest

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime
        async def test_1_advance(looptime):
            assert looptime == 0
            await asyncio.sleep(10)
            assert looptime == 10

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime
        async def test_2_default_keeps_time(looptime):
            assert looptime == 10
            await asyncio.sleep(5)
            assert looptime == 15

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime(start=None)
        async def test_3_explicit_none_keeps_time(looptime):
            assert looptime == 15

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime(start=0)
        async def test_4_explicit_zero_resets_time(looptime):
            assert looptime == 0
            await asyncio.sleep(3)
            assert looptime == 3

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime(start=0.0)
        async def test_5_explicit_float_zero_resets_time(looptime):
            assert looptime == 0
    """)
    result = pytester.runpytest()
    result.assert_outcomes(passed=5, warnings=2)
    result.stdout.fnmatch_lines([
        "*TimeWarning: The time of the event loop moves backwards from 15.0 to 0.0*",
        "*TimeWarning: The time of the event loop moves backwards from 3.0 to 0.0*",
    ])


def test_shared_loop_start_zero_fails_when_time_warning_is_error(pytester):
    pytester.makepyprojecttoml("""
        [tool.pytest.ini_options]
        asyncio_default_fixture_loop_scope = "function"
        filterwarnings = ["error::looptime.TimeWarning"]
    """)
    pytester.makepyfile("""
        import asyncio
        import pytest

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime
        async def test_1_advance(looptime):
            assert looptime == 0
            await asyncio.sleep(10)
            assert looptime == 10

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime(start=None)
        async def test_2_start_none_passes(looptime):
            assert looptime == 10

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime(start=0)
        async def test_3_start_zero_fails(looptime):
            assert looptime == 0

        @pytest.mark.asyncio(loop_scope="module")
        @pytest.mark.looptime
        async def test_4_time_remains_unmodified(looptime):
            assert looptime == 10
    """)
    result = pytester.runpytest()
    result.assert_outcomes(passed=3, failed=1)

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

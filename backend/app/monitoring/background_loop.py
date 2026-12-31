import asyncio


class BackgroundLoop:
    """
    Runs _run_cycle in a worker thread, again and again, with a pause of
    interval_seconds() in between. Each subclass is one independent loop.
    """

    _task = None
    _event_loop = None

    # The error of the last cycle, or None if it went well.
    last_error = None

    @staticmethod
    def interval_seconds() -> float:
        raise NotImplementedError

    @staticmethod
    def _run_cycle():
        raise NotImplementedError

    @classmethod
    def start(cls):
        cls._event_loop = asyncio.get_running_loop()

        if not cls.is_running():
            cls._task = asyncio.create_task(cls._run_forever())

    @classmethod
    def is_running(cls) -> bool:
        return cls._task is not None and not cls._task.done()

    @classmethod
    async def stop(cls):
        if cls._task is None:
            return

        cls._task.cancel()

        try:
            await cls._task
        except asyncio.CancelledError:
            pass

        cls._task = None

    @classmethod
    async def _restart(cls):
        await cls.stop()
        cls.start()

    @classmethod
    def _call_from_thread(cls, coroutine_function, timeout: float):
        if cls._event_loop is None or not cls._event_loop.is_running():
            raise RuntimeError(f"{cls.__name__} is not running in this process")

        asyncio.run_coroutine_threadsafe(
            coroutine_function(), cls._event_loop
        ).result(timeout)

    @classmethod
    def restart_from_thread(cls, timeout: float = 10):
        cls._call_from_thread(cls._restart, timeout)

    @classmethod
    def pause_from_thread(cls, timeout: float = 10):
        cls._call_from_thread(cls.stop, timeout)

    @classmethod
    async def _run_forever(cls):

        while True:

            # The work blocks (reading the CPU takes a full second), so it
            # runs in a thread. Otherwise the whole API would pause with it.
            try:
                await asyncio.to_thread(cls._run_cycle)
                cls.last_error = None

            except Exception as e:
                cls.last_error = f"{type(e).__name__}: {e}"
                print(f"[{cls.__name__} ERROR] {e}")

            await asyncio.sleep(cls.interval_seconds())

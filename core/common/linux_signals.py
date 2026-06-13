import signal
from sys import platform
import logging
logger = logging.getLogger(__name__)

class LinuxSignals:
    def __init__(self):
        self.signal_exit: bool = False
        if platform == "linux" or platform == "linux2":
            logger.info("Платформа linux. Устанавливаем обработчики сигналов для выхода.")
            # signal.signal(signal.SIGINT, signal_exit)
            signal.signal(signal.SIGTERM, self._on_signal_exit)
            signal.signal(signal.SIGQUIT, self._on_signal_exit)

    # def setup_linux_signals(self):
    #     pass

    def _on_signal_exit(self, sig, frame):
        logger.info(f'Получен сигнал на остановку: {sig}')
        self.signal_exit = True


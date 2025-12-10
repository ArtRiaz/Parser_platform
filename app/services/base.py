"""Base service class."""

from abc import ABC

from app.utils.logger import get_logger

logger = get_logger(__name__)


class BaseService(ABC):
    """Base class for services."""

    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)





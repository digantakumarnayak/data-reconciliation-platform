"""
Base adapter interface for data source connectors
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncIterator
from datetime import datetime
import logging

from src.models.reconciliation import DataSourceConfig

logger = logging.getLogger(__name__)


class BaseDataAdapter(ABC):
    """
    Abstract base class for all data source adapters.
    Provides a generic interface for connecting to and extracting data from various sources.
    """
    
    def __init__(self, config: DataSourceConfig):
        """
        Initialize the adapter with configuration
        
        Args:
            config: Data source configuration
        """
        self.config = config
        self.name = config.name
        self.connection = None
        self._is_connected = False
        
    @abstractmethod
    async def connect(self) -> bool:
        """
        Establish connection to the data source
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to the data source"""
        pass
    
    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        """
        Test the connection to the data source
        
        Returns:
            Dict containing connection status and details
        """
        pass
    
    @abstractmethod
    async def fetch_data(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = 0
    ) -> List[Dict[str, Any]]:
        """
        Fetch data from the source
        
        Args:
            filters: Optional filters to apply
            limit: Maximum number of records to fetch
            offset: Number of records to skip
            
        Returns:
            List of records as dictionaries
        """
        pass
    
    @abstractmethod
    async def fetch_data_stream(
        self,
        filters: Optional[Dict[str, Any]] = None,
        batch_size: int = 1000
    ) -> AsyncIterator[List[Dict[str, Any]]]:
        """
        Stream data from the source in batches
        
        Args:
            filters: Optional filters to apply
            batch_size: Number of records per batch
            
        Yields:
            Batches of records as lists of dictionaries
        """
        pass
    
    @abstractmethod
    async def get_record_count(
        self,
        filters: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Get total count of records matching filters
        
        Args:
            filters: Optional filters to apply
            
        Returns:
            Total record count
        """
        pass
    
    @abstractmethod
    async def get_schema(self) -> Dict[str, Any]:
        """
        Get schema information from the data source
        
        Returns:
            Schema information including field names and types
        """
        pass
    
    @property
    def is_connected(self) -> bool:
        """Check if adapter is connected"""
        return self._is_connected
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name='{self.name}', type='{self.config.type}')"

# Made with Bob

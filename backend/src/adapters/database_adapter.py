"""
Database adapter for SQL databases (PostgreSQL, MySQL, SQL Server, etc.)
"""
from typing import Any, Dict, List, Optional, AsyncIterator
import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import text, MetaData, Table
from sqlalchemy.orm import sessionmaker

from src.adapters.base_adapter import BaseDataAdapter
from src.models.reconciliation import DataSourceConfig

logger = logging.getLogger(__name__)


class DatabaseAdapter(BaseDataAdapter):
    """
    Adapter for SQL database connections
    Supports: PostgreSQL, MySQL, SQL Server, Oracle, SQLite
    """
    
    def __init__(self, config: DataSourceConfig):
        super().__init__(config)
        self.engine = None
        self.session_factory = None
        self.metadata = None
        
    async def connect(self) -> bool:
        """Establish database connection"""
        try:
            connection_config = self.config.connection
            
            # Build connection string
            driver = connection_config.get("driver", "postgresql")
            host = connection_config.get("host")
            port = connection_config.get("port")
            database = connection_config.get("database")
            username = connection_config.get("username")
            password = connection_config.get("password")
            
            # Map driver names to SQLAlchemy dialects
            driver_map = {
                "postgresql": "postgresql+asyncpg",
                "mysql": "mysql+aiomysql",
                "sqlserver": "mssql+aioodbc",
                "oracle": "oracle+cx_oracle",
                "sqlite": "sqlite+aiosqlite"
            }
            
            dialect = driver_map.get(driver, driver)
            
            if driver == "sqlite":
                connection_string = f"{dialect}:///{database}"
            else:
                connection_string = f"{dialect}://{username}:{password}@{host}:{port}/{database}"
            
            # Add SSL mode if specified
            ssl_mode = connection_config.get("ssl_mode")
            if ssl_mode:
                connection_string += f"?ssl={ssl_mode}"
            
            # Create async engine
            self.engine = create_async_engine(
                connection_string,
                echo=False,
                pool_size=10,
                max_overflow=20
            )
            
            # Create session factory
            self.session_factory = sessionmaker(
                self.engine,
                class_=AsyncSession,
                expire_on_commit=False
            )
            
            # Test connection
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            
            self._is_connected = True
            logger.info(f"Connected to database: {self.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to database {self.name}: {e}")
            self._is_connected = False
            return False
    
    async def disconnect(self) -> None:
        """Close database connection"""
        if self.engine:
            await self.engine.dispose()
            self._is_connected = False
            logger.info(f"Disconnected from database: {self.name}")
    
    async def test_connection(self) -> Dict[str, Any]:
        """Test database connection"""
        try:
            if not self._is_connected:
                await self.connect()
            
            async with self.engine.connect() as conn:
                result = await conn.execute(text("SELECT 1"))
                await result.fetchone()
            
            return {
                "success": True,
                "message": "Connection successful",
                "database": self.config.connection.get("database")
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    async def fetch_data(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = 0
    ) -> List[Dict[str, Any]]:
        """Fetch data from database"""
        try:
            query_config = self.config.connection.get("query", {})
            
            # Build query
            if "sql" in query_config:
                # Use custom SQL
                query = query_config["sql"]
            else:
                # Build query from table/schema
                schema = query_config.get("schema", "public")
                table = query_config.get("table")
                
                query = f"SELECT * FROM {schema}.{table}"
                
                # Add filters
                if filters:
                    where_clauses = []
                    for key, value in filters.items():
                        if isinstance(value, str):
                            where_clauses.append(f"{key} = '{value}'")
                        else:
                            where_clauses.append(f"{key} = {value}")
                    
                    if where_clauses:
                        query += " WHERE " + " AND ".join(where_clauses)
                
                # Add pagination
                if limit:
                    query += f" LIMIT {limit}"
                if offset:
                    query += f" OFFSET {offset}"
            
            # Execute query
            async with self.engine.connect() as conn:
                result = await conn.execute(text(query))
                rows = result.fetchall()
                
                # Convert to list of dicts
                columns = result.keys()
                data = [dict(zip(columns, row)) for row in rows]
                
                return data
                
        except Exception as e:
            logger.error(f"Error fetching data from {self.name}: {e}")
            raise
    
    async def fetch_data_stream(
        self,
        filters: Optional[Dict[str, Any]] = None,
        batch_size: int = 1000
    ) -> AsyncIterator[List[Dict[str, Any]]]:
        """Stream data from database in batches"""
        offset = 0
        
        while True:
            batch = await self.fetch_data(
                filters=filters,
                limit=batch_size,
                offset=offset
            )
            
            if not batch:
                break
            
            yield batch
            
            if len(batch) < batch_size:
                break
            
            offset += batch_size
    
    async def get_record_count(
        self,
        filters: Optional[Dict[str, Any]] = None
    ) -> int:
        """Get total record count"""
        try:
            query_config = self.config.connection.get("query", {})
            schema = query_config.get("schema", "public")
            table = query_config.get("table")
            
            query = f"SELECT COUNT(*) as count FROM {schema}.{table}"
            
            # Add filters
            if filters:
                where_clauses = []
                for key, value in filters.items():
                    if isinstance(value, str):
                        where_clauses.append(f"{key} = '{value}'")
                    else:
                        where_clauses.append(f"{key} = {value}")
                
                if where_clauses:
                    query += " WHERE " + " AND ".join(where_clauses)
            
            async with self.engine.connect() as conn:
                result = await conn.execute(text(query))
                row = result.fetchone()
                return row[0] if row else 0
                
        except Exception as e:
            logger.error(f"Error getting record count from {self.name}: {e}")
            return 0
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get database schema information"""
        try:
            query_config = self.config.connection.get("query", {})
            schema = query_config.get("schema", "public")
            table = query_config.get("table")
            
            # Get column information
            driver = self.config.connection.get("driver", "postgresql")
            
            if driver == "postgresql":
                query = f"""
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_schema = '{schema}' AND table_name = '{table}'
                    ORDER BY ordinal_position
                """
            elif driver == "mysql":
                query = f"""
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_schema = '{schema}' AND table_name = '{table}'
                    ORDER BY ordinal_position
                """
            else:
                # Generic query
                query = f"SELECT * FROM {schema}.{table} LIMIT 0"
            
            async with self.engine.connect() as conn:
                result = await conn.execute(text(query))
                
                if driver in ["postgresql", "mysql"]:
                    rows = result.fetchall()
                    columns = [
                        {
                            "name": row[0],
                            "type": row[1],
                            "nullable": row[2] == "YES"
                        }
                        for row in rows
                    ]
                else:
                    # Get column names from result
                    columns = [
                        {
                            "name": col,
                            "type": "unknown",
                            "nullable": True
                        }
                        for col in result.keys()
                    ]
                
                return {
                    "table": table,
                    "schema": schema,
                    "columns": columns
                }
                
        except Exception as e:
            logger.error(f"Error getting schema from {self.name}: {e}")
            return {"error": str(e)}

# Made with Bob

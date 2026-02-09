"""
Optimized Cassandra Autocomplete Search Implementation
Minimal implementation for progressive autocomplete.
"""

from cassandra.cluster import Cluster
from cassandra.policies import DCAwareRoundRobinPolicy
from cassandra.query import BatchStatement, ConsistencyLevel
from typing import List, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CassandraAutocomplete:
    """Optimized autocomplete search using Cassandra."""
    
    def __init__(
        self,
        contact_points: List[str] = ['127.0.0.1'],
        keyspace: str = 'autocomplete',
        local_dc: str = 'datacenter1'
    ):
        """Initialize Cassandra connection."""
        self.cluster = Cluster(
            contact_points=contact_points,
            load_balancing_policy=DCAwareRoundRobinPolicy(local_dc=local_dc)
        )
        self.session = self.cluster.connect(keyspace)
        self.session.default_timeout = 30
        self._prepare_statements()
        
    def _prepare_statements(self):
        """Prepare CQL statements for reuse."""
        self.insert_stmt = self.session.prepare(
            "INSERT INTO autocomplete_terms (prefix, full_term) VALUES (?, ?)"
        )
        self.search_stmt = self.session.prepare(
            "SELECT full_term FROM autocomplete_terms WHERE prefix = ? LIMIT ?"
        )
    
    def index_term(self, term: str) -> None:
        """Index a term - creates entries for all prefixes."""
        if not term or not term.strip():
            return
            
        original_term = term.strip()
        term_lower = original_term.lower()
        
        # Batch inserts for better performance
        batch = BatchStatement(consistency_level=ConsistencyLevel.QUORUM)
        batch_size = 0
        max_batch_size = 50
        
        for prefix_length in range(1, len(term_lower) + 1):
            prefix = term_lower[:prefix_length]
            batch.add(self.insert_stmt, (prefix, original_term))
            batch_size += 1
            
            # Execute batch when it reaches max size
            if batch_size >= max_batch_size:
                try:
                    self.session.execute(batch)
                    batch = BatchStatement(consistency_level=ConsistencyLevel.QUORUM)
                    batch_size = 0
                except Exception as e:
                    logger.error(f"Error in batch insert: {e}")
        
        # Execute remaining inserts
        if batch_size > 0:
            try:
                self.session.execute(batch)
            except Exception as e:
                logger.error(f"Error in final batch insert: {e}")
    
    def index_terms_batch(self, terms: List[str]) -> None:
        """Index multiple terms efficiently."""
        for term in terms:
            self.index_term(term)
    
    def search(self, query: str, limit: int = 10, min_chars: int = 1) -> List[str]:
        """Search for autocomplete suggestions - returns list of terms."""
        if not query or len(query.strip()) < min_chars:
            return []
            
        query = query.strip().lower()
        
        try:
            rows = self.session.execute(self.search_stmt, (query, limit * 2))
            seen = set()
            results = []
            
            for row in rows:
                if row.full_term not in seen:
                    results.append(row.full_term)
                    seen.add(row.full_term)
                    if len(results) >= limit:
                        break
            
            return sorted(results, key=str.lower)[:limit]
            
        except Exception as e:
            logger.error(f"Error searching for '{query}': {e}")
            return []
      
    def close(self):
        """Close Cassandra connection."""
        self.cluster.shutdown()


def main():
    """Example usage."""
    autocomplete = CassandraAutocomplete(
        contact_points=['127.0.0.1'],
        keyspace='autocomplete'
    )
    
    sample_terms = [
        "Amazon Echo",
        "Apartment",
        "Apricot",
        "Apple Watch",
        "Applesauce"
    ]
    
    print("Indexing terms...")
    autocomplete.index_terms_batch(sample_terms)
    
    print("\n=== Search Examples ===\n")
    print(f"Search 'a': {autocomplete.search('a', limit=10)}")
    print(f"Search 'ap': {autocomplete.search('ap', limit=10)}")
    print(f"Search 'app': {autocomplete.search('app', limit=10)}")
    print(f"Search 'appl': {autocomplete.search('appl', limit=10)}")
    print(f"Search 'apple': {autocomplete.search('apple', limit=10)}")
    print(f"Search 'apples': {autocomplete.search('apples', limit=10)}")
    
    autocomplete.close()


if __name__ == "__main__":
    main()

-- Cassandra Autocomplete Schema (Optimized)
-- Minimal schema for progressive autocomplete search

CREATE KEYSPACE IF NOT EXISTS autocomplete
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'datacenter1': 1
};

USE autocomplete;

-- Gold standard for high-volume autocomplete
CREATE TABLE IF NOT EXISTS autocomplete_terms (
  prefix text,
  full_term text,
  PRIMARY KEY (prefix, full_term)
) WITH CLUSTERING ORDER BY (full_term ASC);
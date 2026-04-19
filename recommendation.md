#Recommendations

##Architecture for production

Current single threaded workflow is a starting point for a single-machine crawler. But three changes are required before deployment

**Replace BFS with a workflow queue** : Current frontier lives in RAM and is only checkpointed in every 100 disk pages. Under production, millions of URLs and potential process restarts will break this. A persistent queue such as Redis or a lightweight SQL based queue in necessary to withstand heavy user traffic. This seperates fetcher from indexer, survives crashes without crashing the whole frontier and enables horizontal scaling, such that multiple fetchers can read the same queue. More fetchers will result in faster indexing.

**Replace JSON shard files with a proper database** Currently, the database is provided with using '.data' files. Each indexing operation re-reads the whole shard, merges in with the new posting and rewrites the file atomically. At a large scale, re-read operation will dominate the time complexity of indexing operation and will create a bottleneck. Most simple solution is to migrate to SQLite with a simple relation model. 
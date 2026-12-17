//! MemoryBackend trait for all storage backends.

use openjarvis_core::{JARVISError, RetrievalResult};
use serde_json::Value;

pub trait MemoryBackend: Send + Sync {
    fn backend_id(&self) -> &str;
    fn store(
        &self,
        content: &str,
        source: &str,
        metadata: Option<&Value>,
    ) -> Result<String, JARVISError>;
    fn retrieve(
        &self,
        query: &str,
        top_k: usize,
    ) -> Result<Vec<RetrievalResult>, JARVISError>;
    fn delete(&self, doc_id: &str) -> Result<bool, JARVISError>;
    fn clear(&self) -> Result<(), JARVISError>;
    fn count(&self) -> Result<usize, JARVISError>;
}

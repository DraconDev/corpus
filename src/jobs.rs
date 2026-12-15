use rand::Rng;
use serde::Serialize;
use serde_json::Value;
use std::collections::HashMap;
use std::future::Future;
use std::sync::{Arc, Mutex};
use tokio::sync::Semaphore;

#[derive(Debug, Clone, Serialize)]
pub struct Job {
    pub id: String,
    pub status: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub result: Option<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error: Option<String>,
    pub cancel_requested: bool,
}

#[derive(Clone)]
pub struct JobManager {
    jobs: Arc<Mutex<HashMap<String, Job>>>,
    semaphore: Arc<Semaphore>,
}

impl JobManager {
    pub fn new(max_workers: usize) -> Self {
        Self {
            jobs: Arc::new(Mutex::new(HashMap::new())),
            semaphore: Arc::new(Semaphore::new(max_workers.max(1))),
        }
    }

    pub fn start<F, Fut>(&self, work: F) -> Job
    where
        F: FnOnce(String) -> Fut + Send + 'static,
        Fut: Future<Output = Result<Value, String>> + Send + 'static,
    {
        let rand_id: [u8; 16] = rand::rng().random();
        let job = Job {
            id: hex::encode(rand_id),
            status: "queued".to_string(),
            result: None,
            error: None,
            cancel_requested: false,
        };
        let id = job.id.clone();
        {
            let mut map = self.jobs.lock().unwrap();
            map.insert(id.clone(), job.clone());
        }

        let jobs = self.jobs.clone();
        let sem = self.semaphore.clone();
        let job_id = id.clone();
        tokio::spawn(async move {
            let Ok(_permit) = sem.acquire_owned().await else {
                return;
            };
            {
                let mut map = jobs.lock().unwrap();
                if let Some(j) = map.get_mut(&job_id) {
                    if j.cancel_requested {
                        j.status = "cancelled".to_string();
                        return;
                    }
                    j.status = "running".to_string();
                } else {
                    return;
                }
            }

            let outcome = work(job_id.clone()).await;
            let mut map = jobs.lock().unwrap();
            if let Some(j) = map.get_mut(&job_id) {
                if j.cancel_requested {
                    j.status = "cancelled".to_string();
                    return;
                }
                match outcome {
                    Ok(val) => {
                        j.result = Some(val);
                        j.status = "completed".to_string();
                    }
                    Err(err) => {
                        j.error = Some(err);
                        j.status = "failed".to_string();
                    }
                }
            }
        });

        job
    }

    pub fn get(&self, job_id: &str) -> Option<Job> {
        let map = self.jobs.lock().unwrap();
        map.get(job_id).cloned()
    }

    pub fn cancel(&self, job_id: &str) -> Option<Job> {
        let mut map = self.jobs.lock().unwrap();
        let job = map.get_mut(job_id)?;
        if matches!(job.status.as_str(), "queued" | "running") {
            job.cancel_requested = true;
            if job.status == "queued" {
                job.status = "cancelled".to_string();
            }
        }
        Some(job.clone())
    }
}

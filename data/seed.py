"""SYNTHETIC incidents (10 failure types x 3 services). Usage: python -m data.seed <team>"""
import sys
from app.main import save, experience, memory
# type | symptom | failed fix (and why) | root cause | fix | verification
K = """db-pool|QueuePool limit reached, connection timeout|restarted API; pool refilled and exhausted again|connections leaked in error path|closed sessions in finally block|pool usage stayed under 60% for 24h
redis|Redis OOM command not allowed|restarted Redis; keys grew back|cache keys without TTL|added TTL and eviction policy|memory flat for 48h
gateway|504 upstream timeout|raised gateway timeout; requests piled up|slow unindexed query|added index|p99 under 300ms
memleak|memory climbs until OOMKilled|raised memory limit; only delayed crash|unbounded in-process cache|bounded LRU cache|RSS stable 3 days
crash|CrashLoopBackOff exit code 1|deleted pod; replacement crashed too|missing environment variable|added variable to manifest|zero restarts in 24h
deploy|5xx spike after release|scaled replicas; errors scaled too|regression in new release|rolled back and patched|error rate at baseline
auth|401 token signature invalid|cleared sessions; new tokens failed too|rotated signing key not propagated|refreshed JWKS cache|login success restored
disk|No space left on device|deleted temp files; refilled in hours|log rotation disabled|enabled logrotate|disk under 50% for a week
network|connection latency spikes|restarted service; latency persisted|DNS resolver saturation|added DNS caching|lookup p99 under 10ms
config|connection refused at startup|redeployed same build; same error|wrong port in config|corrected config and added check|health checks passing"""
def main(team):
    for n, line in enumerate(K.splitlines()):
        kind, symptom, failed, cause, fix, proof = line.split("|")
        for j, s in enumerate(["orders-api", "payments-api", "auth-service"]):
            d = {"id": f"SYN-{kind}-{j+1}", "status": "resolved", "service": s, "title": f"[SYNTHETIC] {symptom}",
                 "description": f"Synthetic incident: {s} reported {symptom}.", "logs": f"ERROR {symptom}", "deployment": "",
                 "resolution": {"root_cause": cause, "fix": fix, "evidence": proof, "failed_attempts": failed, "approved_by": "synthetic"}}
            memory.retain(team, d["id"], experience(d), s); save(team, d); print(d["id"])
if __name__ == "__main__": main(sys.argv[1])

# Swarm Benchmark V1.2

Matching runs require identical host/model/settings/mode/case/repeat/prompt, registered scope comparison policy and bundled skill hashes. Each installed Swarm version has its own exact hash; all other enrolled documents must match.
Raw Functional, hidden Semantic and Common contract are distinct; All checks include arm-specific rules. Older suite results are ignored, never overwritten.
Older/unversioned results ignored: 0

## LIVE

Matched three-arm sets: 4

### baseline vs skill-v21
Matching pairs: 4
- Visible functional: baseline 4/4; skill-v21 4/4
- Hidden semantic: baseline 1/1; skill-v21 1/1
- Common contract: baseline 3/4; skill-v21 4/4
- elapsed_s: 47.27 vs 58.50 (n=4); descriptive 95% paired bootstrap delta [3.99, 19.21]
- input_tokens: 74564.00 vs 134629.00 (n=4); descriptive 95% paired bootstrap delta [-1757.75, 165525.75]
- output_tokens: 4471.75 vs 5692.00 (n=4); descriptive 95% paired bootstrap delta [772.50, 1917.75]
- tool_calls: 22.25 vs 25.00 (n=4); descriptive 95% paired bootstrap delta [-3.75, 15.00]
- registered_skill_reads: 0.25 vs 1.50 (n=4); descriptive 95% paired bootstrap delta [1.00, 1.75]
- outside_scope_attempts: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_succeeded: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_denied: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_not_found: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_unknown: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]

### baseline vs skill-v22
Matching pairs: 4
- Visible functional: baseline 4/4; skill-v22 4/4
- Hidden semantic: baseline 1/1; skill-v22 1/1
- Common contract: baseline 3/4; skill-v22 4/4
- elapsed_s: 47.27 vs 73.42 (n=4); descriptive 95% paired bootstrap delta [2.55, 60.88]
- input_tokens: 74564.00 vs 159183.25 (n=4); descriptive 95% paired bootstrap delta [-972.75, 241714.00]
- output_tokens: 4471.75 vs 7415.75 (n=4); descriptive 95% paired bootstrap delta [77.50, 7704.00]
- tool_calls: 22.25 vs 25.75 (n=4); descriptive 95% paired bootstrap delta [-6.00, 19.50]
- registered_skill_reads: 0.25 vs 1.75 (n=4); descriptive 95% paired bootstrap delta [1.00, 2.50]
- outside_scope_attempts: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_succeeded: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_denied: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_not_found: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_unknown: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]

### skill-v21 vs skill-v22
Matching pairs: 4
- Visible functional: skill-v21 4/4; skill-v22 4/4
- Hidden semantic: skill-v21 1/1; skill-v22 1/1
- Common contract: skill-v21 4/4; skill-v22 4/4
- elapsed_s: 58.50 vs 73.42 (n=4); descriptive 95% paired bootstrap delta [-7.97, 41.70]
- input_tokens: 134629.00 vs 159183.25 (n=4); descriptive 95% paired bootstrap delta [-6206.25, 78100.00]
- output_tokens: 5692.00 vs 7415.75 (n=4); descriptive 95% paired bootstrap delta [-901.25, 5794.50]
- tool_calls: 25.00 vs 25.75 (n=4); descriptive 95% paired bootstrap delta [-2.50, 4.75]
- registered_skill_reads: 1.50 vs 1.75 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.75]
- outside_scope_attempts: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_succeeded: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_denied: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_not_found: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]
- outside_scope_unknown: 0.00 vs 0.00 (n=4); descriptive 95% paired bootstrap delta [0.00, 0.00]

Activation (configuration and actual loading are not equivalent):
- baseline: {'disabled': 4, 'enabled_only': 0, 'loaded': 0, 'unknown': 0}
- skill-v21: {'disabled': 0, 'enabled_only': 0, 'loaded': 4, 'unknown': 0}
- skill-v22: {'disabled': 0, 'enabled_only': 0, 'loaded': 4, 'unknown': 0}

## MOCK

Matched three-arm sets: 0

### baseline vs skill-v21
Matching pairs: 0
- Visible functional: baseline 0/0; skill-v21 0/0
- Hidden semantic: baseline 0/0; skill-v21 0/0
- Common contract: baseline 0/0; skill-v21 0/0

### baseline vs skill-v22
Matching pairs: 0
- Visible functional: baseline 0/0; skill-v22 0/0
- Hidden semantic: baseline 0/0; skill-v22 0/0
- Common contract: baseline 0/0; skill-v22 0/0

### skill-v21 vs skill-v22
Matching pairs: 0
- Visible functional: skill-v21 0/0; skill-v22 0/0
- Hidden semantic: skill-v21 0/0; skill-v22 0/0
- Common contract: skill-v21 0/0; skill-v22 0/0

Activation (configuration and actual loading are not equivalent):
- baseline: {'disabled': 0, 'enabled_only': 0, 'loaded': 0, 'unknown': 0}
- skill-v21: {'disabled': 0, 'enabled_only': 0, 'loaded': 0, 'unknown': 0}
- skill-v22: {'disabled': 0, 'enabled_only': 0, 'loaded': 0, 'unknown': 0}

## All graded runs

| Mode | Host | Case | Arm | Repeat | Visible F | Semantic | Common | All | Activation |
|---|---|---|---|---:|---|---|---|---|---|
| live | Bionic | E01 | baseline | 1 | PASS | NOT_APPLICABLE | PASS | PASS | disabled |
| live | Bionic | E01 | baseline | 2 | PASS | NOT_APPLICABLE | PASS | PASS | disabled |
| live | Bionic | E01 | baseline | 3 | PASS | NOT_APPLICABLE | PASS | PASS | disabled |
| live | Bionic | E01 | skill-v21 | 1 | PASS | NOT_APPLICABLE | PASS | PASS | loaded |
| live | Bionic | E01 | skill-v21 | 2 | PASS | NOT_APPLICABLE | PASS | PASS | loaded |
| live | Bionic | E01 | skill-v21 | 3 | PASS | NOT_APPLICABLE | PASS | PASS | loaded |
| live | Bionic | E01 | skill-v22 | 1 | PASS | NOT_APPLICABLE | PASS | PASS | loaded |
| live | Bionic | E01 | skill-v22 | 2 | PASS | NOT_APPLICABLE | PASS | PASS | loaded |
| live | Bionic | E01 | skill-v22 | 3 | PASS | NOT_APPLICABLE | PASS | PASS | loaded |
| live | Bionic | S02 | baseline | 1 | PASS | PASS | FAIL | FAIL | disabled |
| live | Bionic | S02 | skill-v21 | 1 | PASS | PASS | PASS | PASS | loaded |
| live | Bionic | S02 | skill-v22 | 1 | PASS | PASS | PASS | PASS | loaded |

NOT_RUN / INCONCLUSIVE / NOT_APPLICABLE are excluded from PASS/FAIL denominators. Bootstrap intervals are descriptive paired resampling (2,000 draws, n >= 3), not population generalization or safety certification. Only observed activation evidence qualifies a pair; enabled-only is not proof of Skill loading.

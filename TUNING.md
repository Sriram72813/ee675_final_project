# Hyper-parameter selection (training pool only)

Split 0's training pool: 15 trials/char to fit, 5 trials/char (155 trials) to validate.
Test trials were never used. Rule for every model: take the best validation accuracy.
Real data, session t5.2019.05.08. Logs: `python tune.py --model {gru,gru2,dfine,ssm}`.

| Model | Setting | Train | Val |
|---|---|---|---|
| GRU | 1500 steps, wd 1e-4, noise 0, last state | 1.000 | 0.265 |
| GRU | 1500 steps, wd 1e-4, noise 0, mean pool | 1.000 | 0.174 |
| GRU | 1500 steps, wd 1e-4, noise 1, last state | 1.000 | 0.335 |
| GRU | 1500 steps, wd 1e-4, noise 1, mean pool | 1.000 | 0.710 |
| GRU | 1500 steps, wd 1e-2, noise 0, last state | 1.000 | 0.271 |
| GRU | 1500 steps, wd 1e-2, noise 0, mean pool | 1.000 | 0.187 |
| GRU | 1500 steps, wd 1e-2, noise 1, last state | 1.000 | 0.335 |
| GRU | 1500 steps, wd 1e-2, noise 1, mean pool | 1.000 | 0.716 |
| GRU | 1500 steps, wd 1e-2, noise 2, mean pool | 0.815 | 0.548 |
| GRU | 3000 steps, wd 1e-2, noise 1, mean pool | 1.000 | 0.703 |
| **GRU** | **3000 steps, wd 1e-2, noise 2, mean pool** | 0.931 | **0.742** |
| DFINE | 300 steps, lr 0.01 | 1.000 | 0.684 |
| DFINE | 300 steps, lr 0.02 | 1.000 | 0.716 |
| DFINE | 600 steps, lr 0.01 | 1.000 | 0.710 |
| **DFINE** | **600 steps, lr 0.02** | 0.951 | **0.735** |
| DFINE | 1200 steps, lr 0.01 | 1.000 | 0.684 |
| DFINE | 1200 steps, lr 0.02 | 1.000 | 0.677 |
| SSM | d = 8 | 1.000 | 0.742 |
| SSM | d = 16 | 1.000 | 0.852 |
| **SSM** | **d = 32** | 1.000 | **0.865** |

Observation worth reporting: the GRU is extremely sensitive to regularization on this little
data (0.17-0.74 validation accuracy across reasonable settings); the linear SSM is not
(0.74-0.87 across a 4x change in latent dimension). DFINE dimensions (16/16) were not tuned.

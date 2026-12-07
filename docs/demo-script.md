# Three-minute Guided Demo

| Time | On screen | What to explain |
| --- | --- | --- |
| 0:00–0:30 | From the overview, select **Guided Demo**, then **Run readiness checks**. | Healthcare Policy Assistant uses a private ACR image. A request can point to the correct registry and identity while the image pull is still blocked. |
| 0:30–1:05 | Select **Inspect failed connection** or the red **Pull authorization** arrow. | The app-to-identity binding passes. **ACR-002** shows the identity and target repository have no compatible pull grant in the synthetic snapshot. |
| 1:05–1:45 | In the evidence panel, select **Review Bicep**. Show the role, registry scope, and review owner, then select **Apply simulated change**. | Conventional RBAC uses AcrPull at registry scope. The ABAC fixture proposes Container Registry Repository Reader scoped to the exact repository. A reported failure does not justify granting write access or broader scope. |
| 1:45–2:10 | Run readiness again. Show the connection turning green and **Configuration ready**. | Green comes from the recomputed ACR-002 result. Registry network, propagation, and image availability are evaluated separately using local evidence. |
| 2:10–3:00 | Select **View deployment → Simulate deployment → View demo audit history**. Show the role assignment, validation, and deployment events, then use **Reset demo**. | Reset starts a fresh fixture and keeps completed runs in workspace history. Live connectivity, publication, and runtime health require separate Azure verification. |

For a follow-up question about drift, load **Configuration drift** from **Demo scenarios**. **Infrastructure** shows the desired region and owner next to the independent observations. **Readiness Checks** shows Unknown for the missing regional data endpoint DNS evidence.

![Failed pull authorization with topology evidence](images/acr-readiness.png)

![Passing pull authorization after simulated remediation](images/acr-revalidated.png)

[Configuration drift comparison](images/configuration-drift.png) · [Mobile topology](images/mobile-topology.png)

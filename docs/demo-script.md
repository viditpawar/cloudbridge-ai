# Three-minute demonstration

| Time | Action | What to say |
| --- | --- | --- |
| 0:00–0:30 | Open the overview and select **Demo scenarios → Missing ACR pull authorization**. | A private image pull crosses Container Apps, managed identity, and registry authorization. A missing link can delay an otherwise healthy workload. CloudBridge checks those links from local Azure configuration evidence. |
| 0:30–1:10 | Select **Run readiness checks**. Read **Deployment blocked**, then show **ACR-002** for Healthcare Policy Assistant in Development. | The identity exists, is attached to the app, and is selected for registry authentication. The registry snapshot lists no compatible pull assignment for the identity’s principal. |
| 1:10–1:55 | Select **Review proposed Bicep change**. Show the role, registry scope, principal ID, and review owner. | The conventional registry uses AcrPull at registry scope. An ABAC-enabled registry uses Container Registry Repository Reader with an exact repository condition. Central Cloud Engineering owns the privileged change. |
| 1:55–2:25 | Select **Apply simulated change**, then run readiness again. Show **ACR-002 Passed** and **Configuration ready**. | The application updated the local role-assignment evidence and reran the same Python rules. The check confirms configuration readiness. A live image pull and runtime health require separate verification. |
| 2:25–3:00 | Select **View deployment**, then **Simulate deployment**. Show the healthy revision. If time permits, load **Failed application revision** and select **Simulate rollback**. | The workspace records simulated release and rollback events. Production also has a separate example approval gate. The local demo has a $0.00 cloud cost. |

Load a new copy of any scenario to repeat the demonstration. Restart the server to restore the original dashboard seed data.

![ACR-002 blocking the simulated image pull](images/acr-readiness.png)

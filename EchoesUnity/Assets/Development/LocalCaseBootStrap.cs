#if UNITY_EDITOR
using UnityEngine;

public class LocalCaseBootStrap : MonoBehaviour
{
    [SerializeField] private TextAsset DevelopmentCase;

    private void Start()
    {
        var manager = CaseManager.Instance;
        if (manager == null || manager.hasCase || manager.hasInvestigation) return;

        // Only a direct editor start may load the fixture, even after a failed live request.
        var api = CaseAPIService.Instance;
        if (api != null && api.LiveRequested) return;

        var local = LocalInvestigationService.Instance;
        if (DevelopmentCase == null || local == null)
        {
            Debug.LogError("Local play requires the development case and investigation service.");
            return;
        }

        var data = JsonUtility.FromJson<CaseData>(DevelopmentCase.text);
        if (data == null || !local.Initialize(data)) return;

        manager.setCase(data);
        if (manager.CurrentCase != data) return;
        var state = local.GetInvestigation();
        if (state == null)
        {
            manager.ClearCase();
            return;
        }
        manager.SetInvestigation(state);
    }
}
#endif

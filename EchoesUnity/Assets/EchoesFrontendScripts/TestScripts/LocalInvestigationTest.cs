#if UNITY_EDITOR

using UnityEngine;

public class LocalInvestigationTest : MonoBehaviour
{
    [SerializeField] private TextAsset developmentCase;

    private void Start()
    {
        if (developmentCase == null)
        {
            Debug.LogError("Development case missing.");
            return;
        }

        CaseData caseData =
            JsonUtility.FromJson<CaseData>(developmentCase.text);

        if (caseData == null)
        {
            Debug.LogError("Case parsing failed.");
            return;
        }

        CaseManager.Instance.setCase(caseData);

        bool initialized = LocalInvestigationService.Instance.Initialize(caseData);

        Debug.Log("Initialization Status: " + initialized);
    }
}

#endif
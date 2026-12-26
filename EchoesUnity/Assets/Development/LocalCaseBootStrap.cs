#if UNITY_EDITOR

using UnityEngine;

public class LocalCaseBootStrap : MonoBehaviour
{
    [SerializeField] private TextAsset DevelopmentCase;

    private void Start()
    {
        if (CaseManager.Instance == null || LocalInvestigationService.Instance == null)
        {
            Debug.Log("no case found");
            return;
        }
        if (CaseManager.Instance.hasCase || CaseManager.Instance.hasInvestigation)
        {
            Debug.Log("investigation data already exists");
            return;
        }
        if (DevelopmentCase == null)
        {
            Debug.Log("No interrogationd data found in provided text asset");
            return;
        }

        CaseData caseData = JsonUtility.FromJson<CaseData>(DevelopmentCase.text);

        if(caseData == null)
        {
            Debug.Log("empty case data");
            return;
        }

        CaseManager.Instance.setCase(caseData);

        bool initilized = LocalInvestigationService.Instance.Initialize(caseData);

        if(!initilized) return;

        InvestigationData investigation = LocalInvestigationService.Instance.GetInvestigation();

        if(investigation == null) return;

        CaseManager.Instance.SetInvestigation(investigation);

        Debug.Log("Local gameplay initilized");
    }
}

#endif
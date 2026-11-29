using TMPro;
using UnityEngine;

public class CaseIntroductionUI : MonoBehaviour
{
    [Header("Case Introduction Text")]
    [SerializeField] private TMP_Text caseTitle;
    [SerializeField] private TMP_Text caseIntroduction;
    [SerializeField] private TMP_Text crimeSceneDescription;

    void Start()
    {
        DisplayIntroductionText();
    }

    private void DisplayIntroductionText()
    {
        if(CaseManager.Instance == null || CaseManager.Instance.CurrentCase == null)
        {
            Debug.Log("No case data found");
            return;
        }

        CaseData currentCase = CaseManager.Instance.CurrentCase;

        caseTitle.text = currentCase.title;
        caseIntroduction.text = currentCase.introduction;
        crimeSceneDescription.text = currentCase.crime_scene_description;
    }
}

using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class CaseIntroductionUI : MonoBehaviour
{
    [Header("Case Introduction Text")]
    [SerializeField] private TMP_Text caseTitle;
    [SerializeField] private TMP_Text caseIntroduction;
    [SerializeField] private TMP_Text crimeSceneDescription;

    [Header("Image Library")]
    [SerializeField] private CaseImageLibrary imageLibrary;

    [Header("Overview Images")]
    [SerializeField] private Image VictimPhoto;
    [SerializeField] private Image suspectPhoto;
    [SerializeField] private Image evidencePhoto;

    void Start()
    {
        DisplayIntroductionText();
        DisplayOverviewImages();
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

    private void DisplayOverviewImages()
    {
        CaseData currentCase = CaseManager.Instance?.CurrentCase;

        if(currentCase == null)
        {
            Debug.LogError("ERROR 404 : NO CASE DATA FOUND");
            return;
        }

        if(currentCase.victimData != null)
        {
            VictimPhoto.sprite=imageLibrary.GetVictimImage(currentCase.victimData.image_id); 
        }

        if(currentCase.suspects != null && currentCase.suspects.Length > 0)
        {
            suspectPhoto.sprite=imageLibrary.GetSuspectImage(currentCase.suspects[0].image_id);
        }

        if(currentCase.clues != null && currentCase.clues.Length > 0)
        {
            evidencePhoto.sprite=imageLibrary.GetEvidenceImage(currentCase.clues[0].image_id);
        }
    }
}

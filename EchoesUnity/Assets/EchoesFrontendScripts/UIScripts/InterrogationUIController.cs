using System.Collections;
using TMPro;
using Unity.VisualScripting;
using UnityEngine;
using UnityEngine.UI;

public class InterrogationUIController : MonoBehaviour
{
    [Header("Image library")]
    [SerializeField] private CaseImageLibrary imageLibrary;

    [Header("Suspect info")]
    [SerializeField] private Image Suspectportrait;
    [SerializeField] private TMP_Text AdditionalData;
    [SerializeField] private TMP_Text SuspectName;

    [Header("Dialogue info")]
    [SerializeField] private TMP_Text DialogueText;
    [SerializeField] private Button ContinueButton;

    [Header("Question Data")]
    [SerializeField] private GameObject QuestionPanel;
    [SerializeField] private Button[] QuestionButton;
    [SerializeField] private TMP_Text[] QuestionText;

    [Header("Navigation")]
    [SerializeField] private Button CaseFileButton;
    [SerializeField] private Button JournalButton;

    CaseManager caseManager;

    private IEnumerator Start()
    {
        yield return null;

        caseManager = CaseManager.Instance;

        if (caseManager == null || !caseManager.hasCase || !caseManager.hasInvestigation)
        {
            Debug.Log("case data or investigation invalid ");
            yield break;
        }

        DisplayCurrentSuspect();
    }

    private void DisplayCurrentSuspect()
    {
        SuspectData suspect = caseManager.Currentsuspect;

        if (suspect == null)
        {
            Debug.Log("suspect data is empty");
            return;
        }

        SuspectName.text = suspect.name;
        Suspectportrait.sprite = imageLibrary.GetSuspectImage(suspect.image_id);
        AdditionalData.text = caseManager.CurrentInvestigationData.additional_details.GetDetails(suspect.id);

        DialogueText.text = suspect.alibi;
        ContinueButton.gameObject.SetActive(false);

        Debug.Log("displaying suspect: " + suspect.name);
        DisplayQuestions(suspect.id);
    }

    private void DisplayQuestions(string SuspectID)
    {
        SuspectRoundData roundData = caseManager.CurrentInvestigationData.available.GetRound(SuspectID);

        if (roundData == null || roundData.questions == null)
        {
            QuestionPanel.SetActive(false);
            Debug.Log("no question data found");
            return;
        }

        if(QuestionButton.Length!=3 || QuestionText.Length!=3 || roundData.questions.Length != 3)
        {
            Debug.Log("invalid question configuration");
            return;
        }

        QuestionPanel.SetActive(true);

       for(int i = 0; i < roundData.questions.Length; i++)
        {
            QuestionText[i].text=roundData.questions[i].question;
            QuestionButton[i].interactable=false;
        }

        Debug.Log("Displaying round: "+roundData.round);
    }
}

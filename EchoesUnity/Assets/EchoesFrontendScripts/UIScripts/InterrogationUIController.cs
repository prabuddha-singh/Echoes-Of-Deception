using System.Collections;
using TMPro;
using Unity.VisualScripting;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.SceneManagement;
using System.Linq;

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

    [Header("Typing animation")]
    [SerializeField] private TypeWriterEffect dialogueTypeWriter;

    [Header("journal")]
    [SerializeField] private JournalUIController journalUIController;

    private bool isProcessing = false;
    private bool isDisplayingAnswer = false;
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
        ContinueButton.onClick.AddListener(OnContinueClicked);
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
        Suspectportrait.sprite = imageLibrary.GetInterrogationImage(suspect.image_id);
        AdditionalData.text = caseManager.CurrentInvestigationData.additional_details.GetDetails(suspect.id);

        if (caseManager.isCurrentSuspectComplete())
        {
            caseManager.hasPendingAnswer=false;
            isDisplayingAnswer = false;
            QuestionPanel.SetActive(false);
            ContinueButton.gameObject.SetActive(false);
            OnSuspectCompleted();
            return;
        }

        if (caseManager.hasPendingAnswer)
        {
            RestorePendingAnswer();
            return;
        }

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

        if (QuestionButton.Length != 3 || QuestionText.Length != 3 || roundData.questions.Length != 3)
        {
            Debug.Log("invalid question configuration");
            return;
        }

        QuestionPanel.SetActive(true);

        for (int i = 0; i < roundData.questions.Length; i++)
        {
            QuestionData question = roundData.questions[i];
            QuestionText[i].text = roundData.questions[i].question;
            QuestionButton[i].onClick.RemoveAllListeners();
            QuestionButton[i].onClick.AddListener(() => OnQuestionAnswered(question.id));
            QuestionButton[i].interactable = true;
        }

        Debug.Log("Displaying round: " + roundData.round);
    }

    private void OnContinueClicked()
    {
        if (isProcessing || !isDisplayingAnswer) return;

        if (dialogueTypeWriter.IsTyping)
        {
            dialogueTypeWriter.Skip();
            return;
        }

        caseManager.hasPendingAnswer = false;
        isDisplayingAnswer = false;
        ContinueButton.gameObject.SetActive(false);

        if (caseManager.isCurrentSuspectComplete())
        {
            OnSuspectCompleted();
            return;
        }

        DisplayQuestions(caseManager.Currentsuspect.id);
    }

    private void OnSuspectCompleted()
    {
        ContinueButton.gameObject.SetActive(false);
        QuestionPanel.SetActive(false);
        journalUIController.OpenJournalAfterInterrogation();
    }

    private void OnQuestionAnswered(string QuestionID)
    {
        if (isProcessing || isDisplayingAnswer)
        {
            return;
        }

        isProcessing = true;
        QuestionPanel.SetActive(false);

#if UNITY_EDITOR
        LocalInvestigationService service = LocalInvestigationService.Instance;

        if (service == null || !service.IsInitilaized)
        {
            QuestionPanel.SetActive(true);
            Debug.LogError("No investigation service assigned in local editor");
            isProcessing = false;
            return;
        }

        JournalEntryData response = service.Interrogate(QuestionID);

        if (response == null)
        {
            Debug.Log("Interrogation failed check local service script");
            isProcessing = false;
            QuestionPanel.SetActive(true);
            return;
        }

        InvestigationData updatedState = service.GetInvestigation();

        if (updatedState == null)
        {
            isProcessing = false;
            Debug.Log("failed to retrieve interrogation state");
            return;
        }

        caseManager.SetInvestigation(updatedState);

        DisplayAnswer(response);

#else
        
         Debug.LogError("Live interrogation is not active");
         QuestionPanel.SetActive(true);


#endif

        isProcessing = false;
    }

    private void DisplayAnswer(JournalEntryData response)
    {
        caseManager.hasPendingAnswer = true;
        isDisplayingAnswer = true;
        DialogueText.text = response.answer;
        Suspectportrait.sprite = imageLibrary.GetInterrogationImage(caseManager.Currentsuspect.image_id,response.emotion);
        dialogueTypeWriter.Play(DialogueText,response.answer);
        ContinueButton.gameObject.SetActive(true);
    }

    public void OpenCaseFile()
    {
        if(dialogueTypeWriter.IsTyping) dialogueTypeWriter.Skip();
        SceneManager.LoadScene("CaseIntroduction");
    }

    private void RestorePendingAnswer()
    {
        JournalEntryData lastentry = caseManager.CurrentInvestigationData.journal.LastOrDefault(entry => entry.suspect_id == caseManager.CurrentCase.id);
        if(lastentry == null)
        {
            Debug.Log("no pending entry found");
            caseManager.hasPendingAnswer = false;
            DisplayCurrentSuspect();
            return;
        }
        isDisplayingAnswer = true;
        DialogueText.text = lastentry.answer;
        QuestionPanel.SetActive(true);
        DialogueText.maxVisibleCharacters = int.MaxValue;
        Suspectportrait.sprite = imageLibrary.GetInterrogationImage(caseManager.Currentsuspect.image_id,lastentry.emotion);
        ContinueButton.gameObject.SetActive(true);
    }

    private void AdvanceSuspect()
    {
        if(caseManager.IsLastSuspect())  return;

        if(!caseManager.MoveToNextSuspect()) return;

        journalUIController.HideJournal();
        DisplayCurrentSuspect();
    }

    private void OnEnable()
    {
        journalUIController.OnContinueRequested += AdvanceSuspect;
    }

    private void OnDisable()
    {
        journalUIController.OnContinueRequested -= AdvanceSuspect;
    }
}

using System;
using System.Collections;
using System.Linq;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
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

    [Header("Typing animation")]
    [SerializeField] private TypeWriterEffect dialogueTypeWriter;

    [Header("journal")]
    [SerializeField] private JournalUIController journalUIController;

    private bool isProcessing;
    private bool isDisplayingAnswer;
    private bool leavingScene;
    private CaseManager caseManager;
    private CaseAPIService liveApi;
#if UNITY_EDITOR
    private LocalInvestigationService local;
#endif
    private int pendingRound;
    private string confirmedQuestion;

    private IEnumerator Start()
    {
        // Let the editor bootstrap and JournalUIController.Start finish first.
        yield return null;
        caseManager = CaseManager.Instance;
        if (caseManager == null || !caseManager.hasCase || !caseManager.hasInvestigation)
        {
            Debug.LogError("No initialized investigation.");
            yield break;
        }

        var api = CaseAPIService.Instance;
        if (api != null && api.LiveCase == caseManager.CurrentCase)
            liveApi = api;
#if UNITY_EDITOR
        else if ((api == null || !api.LiveRequested) && LocalInvestigationService.Instance != null &&
                 LocalInvestigationService.Instance.IsInitilaized)
            local = LocalInvestigationService.Instance;
#endif
        else
        {
            Debug.LogError("No matching investigation service.");
            yield break;
        }

        ContinueButton.onClick.AddListener(OnContinueClicked);
        DisplayCurrentSuspect();
    }

    private void SetPortrait(string emotion = "neutral")
    {
        if (Suspectportrait == null) return;
        var sprite = imageLibrary == null ? null :
            imageLibrary.GetInterrogationImage(caseManager.Currentsuspect.image_id, emotion ?? "neutral");
        Suspectportrait.sprite = sprite;
        Suspectportrait.enabled = sprite != null;
    }

    private void DisplayCurrentSuspect()
    {
        var suspect = caseManager.Currentsuspect;
        if (suspect == null) return;

        SuspectName.text = suspect.name;
        SetPortrait();
        AdditionalData.text = caseManager.CurrentInvestigationData.additional_details?.GetDetails(suspect.id) ?? "";
        isDisplayingAnswer = false;
        QuestionPanel.SetActive(false);
        ContinueButton.gameObject.SetActive(false);

        if (caseManager.isCurrentSuspectComplete())
        {
            caseManager.hasPendingAnswer = false;
            OnSuspectCompleted();
            return;
        }

        if (caseManager.hasPendingAnswer)
        {
            var entry = caseManager.CurrentInvestigationData.journal.LastOrDefault(
                item => item != null && item.suspect_id == suspect.id);
            if (entry != null)
            {
                DisplayAnswer(entry, false);
                return;
            }
            caseManager.hasPendingAnswer = false;
        }

        DialogueText.maxVisibleCharacters = int.MaxValue;
        DialogueText.text = suspect.alibi;
        DisplayQuestions(suspect.id);
    }

    private void DisplayQuestions(string suspectId)
    {
        var round = caseManager.CurrentInvestigationData.available?.GetRound(suspectId);
        if (round?.questions?.Length != 3 || QuestionButton?.Length != 3 || QuestionText?.Length != 3)
        {
            QuestionPanel.SetActive(false);
            Debug.LogError("Expected three questions and three assigned buttons and labels.");
            return;
        }

        for (int i = 0; i < round.questions.Length; i++)
        {
            var question = round.questions[i];
            QuestionText[i].text = question.question;
            QuestionButton[i].onClick.RemoveAllListeners();
            QuestionButton[i].onClick.AddListener(() => OnQuestionAnswered(question.id));
            QuestionButton[i].interactable = true;
        }
        QuestionPanel.SetActive(true);
    }

    private async void OnContinueClicked()
    {
        if (isProcessing || leavingScene || journalUIController.IsOpen) return;
        if (pendingRound != 0)
        {
            await ResolveLiveRoundAsync(null);
            return;
        }
        if (!isDisplayingAnswer) return;
        if (dialogueTypeWriter.IsTyping)
        {
            dialogueTypeWriter.Skip();
            return;
        }

        caseManager.hasPendingAnswer = false;
        isDisplayingAnswer = false;
        ContinueButton.gameObject.SetActive(false);
        if (caseManager.isCurrentSuspectComplete())
            OnSuspectCompleted();
        else
            DisplayQuestions(caseManager.Currentsuspect.id);
    }

    private void OnSuspectCompleted()
    {
        ContinueButton.gameObject.SetActive(false);
        QuestionPanel.SetActive(false);
        journalUIController.OpenJournalAfterInterrogation();
    }

    private async void OnQuestionAnswered(string questionId)
    {
        if (isProcessing || leavingScene || pendingRound != 0 || isDisplayingAnswer ||
            journalUIController.IsOpen || caseManager.isCaseClosed) return;

        var suspect = caseManager.Currentsuspect;
        var round = caseManager.CurrentInvestigationData.available?.GetRound(suspect.id);
        if (round?.questions == null || !round.questions.Any(q => q.id == questionId)) return;

        if (liveApi != null)
        {
            pendingRound = round.round;
            await ResolveLiveRoundAsync(questionId);
            return;
        }

#if UNITY_EDITOR
        if (local == null || !local.IsInitilaized) return;
        isProcessing = true;
        try
        {
            var answer = local.Interrogate(questionId);
            if (answer == null) return;
            var state = local.GetInvestigation();
            if (state == null) return;
            caseManager.SetInvestigation(state);
            DisplayAnswer(answer);
        }
        finally
        {
            isProcessing = false;
        }
#endif
    }

    // A null selection retries only the read. Never replay a POST after a lost response.
    private async Task ResolveLiveRoundAsync(string questionId)
    {
        var data = caseManager.CurrentCase;
        var suspect = caseManager.Currentsuspect;
        isProcessing = true;
        CaseFileButton.interactable = false;
        JournalButton.interactable = false;
        QuestionPanel.SetActive(false);
        ContinueButton.gameObject.SetActive(false);
        DialogueText.maxVisibleCharacters = int.MaxValue;
        DialogueText.text = "Checking the investigation...";

        try
        {
            if (questionId != null)
            {
                try
                {
                    var receipt = await liveApi.InterrogateAsync(data.id, questionId);
                    confirmedQuestion = receipt.id;
                }
                catch (Exception error)
                {
                    Debug.LogWarning($"Checking question outcome ({error.GetType().Name}).");
                }
            }

            if (!this || !caseManager || caseManager.CurrentCase != data) return;
            var state = await liveApi.GetPlayableStateAsync(data);
            if (!this || !caseManager || caseManager.CurrentCase != data ||
                caseManager.Currentsuspect != suspect) return;

            var recorded = state.journal.FirstOrDefault(entry =>
                entry.suspect_id == suspect.id && entry.round == pendingRound);
            if (confirmedQuestion != null && recorded?.id != confirmedQuestion)
                throw new InvalidOperationException("Awaiting confirmed journal entry.");
            if (recorded == null && state.available.GetRound(suspect.id)?.round != pendingRound)
                throw new InvalidOperationException("Inconsistent investigation round.");

            caseManager.SetInvestigation(state);
            pendingRound = 0;
            confirmedQuestion = null;
            if (recorded != null)
                DisplayAnswer(recorded);
            else
            {
                DialogueText.text = "No answer was recorded. Choose a question.";
                DisplayQuestions(suspect.id);
            }
        }
        catch (Exception error)
        {
            if (!this || !caseManager || caseManager.CurrentCase != data) return;
            Debug.LogWarning($"Investigation refresh failed ({error.GetType().Name}).");
            DialogueText.text = "Unable to refresh the investigation. Press Continue to check again.";
            ContinueButton.gameObject.SetActive(true);
        }
        finally
        {
            if (this)
            {
                isProcessing = false;
                CaseFileButton.interactable = pendingRound == 0;
                JournalButton.interactable = pendingRound == 0;
            }
        }
    }

    private void DisplayAnswer(JournalEntryData response, bool animate = true)
    {
        QuestionPanel.SetActive(false);
        caseManager.hasPendingAnswer = true;
        isDisplayingAnswer = true;
        SetPortrait(response.emotion);
        if (animate)
            dialogueTypeWriter.Play(DialogueText, response.answer);
        else
        {
            DialogueText.text = response.answer;
            DialogueText.maxVisibleCharacters = int.MaxValue;
        }
        ContinueButton.gameObject.SetActive(true);
    }

    public void OpenCaseFile()
    {
        caseManager.returnToAccusation = false;
        if (isProcessing || leavingScene || pendingRound != 0 || journalUIController.IsOpen) return;
        leavingScene = true;
        if (dialogueTypeWriter.IsTyping) dialogueTypeWriter.Skip();
        SceneManager.LoadScene("CaseIntroduction");
    }

    private void AdvanceSuspect()
    {
        if (caseManager.IsLastSuspect())
        {
            SceneManager.LoadScene("AccusationScene");
            return;
        }
        if (isProcessing || leavingScene || pendingRound != 0 || !journalUIController.IsOpen || !caseManager.MoveToNextSuspect()) return;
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

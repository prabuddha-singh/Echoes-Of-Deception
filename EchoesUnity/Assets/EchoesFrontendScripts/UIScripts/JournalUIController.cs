using System.Collections;
using System.Linq;
using TMPro;
using Unity.VisualScripting;
using UnityEngine;
using UnityEngine.UI;

public class JournalUIController : MonoBehaviour
{
    [Header("JournalCanvas")]
    [SerializeField] private CanvasGroup JournalCanvas;

    [Header("Journal navigation")]
    [SerializeField] private Button prevButton;
    [SerializeField] private Button nextButton;
    [SerializeField] private Button ContinueButton;
    [SerializeField] private TMP_Text ContinueButtonText;
    [SerializeField] private Button CloseButton;

    [Header("Page Information")]
    [SerializeField] private TMP_Text suspectName;
    [SerializeField] private TMP_Text pageNumber;

    [Header("Interrogation Statement")]
    [SerializeField] private TMP_Text[] QuestionTexts;
    [SerializeField] private TMP_Text[] AnswerTexts;

    [Header("Scrolling")]
    [SerializeField] private ScrollRect journalScroll;

    [Header("Typing Animation")]
    [SerializeField] private TypeWriterEffect journalTypewriter;

    [SerializeField] private float statementDelay = 0.25f;

    private JournalEntryData[] currentEntries;

    private int currentEntryIndex;

    private bool isJournalTyping;

    private Coroutine delayCoroutine;

    private CaseManager caseManager;
    private int currentPageIndex;
    private bool isJournalManuallyOpen;
    public event System.Action OnContinueRequested;
    public bool IsOpen { get; private set; }

    void Awake()
    {
        ContinueButton.onClick.AddListener(OnContinueClicked);
        prevButton.onClick.AddListener(ShowPrevPage);
        nextButton.onClick.AddListener(ShowNextPage);
        CloseButton.onClick.AddListener(HideJournal);
        HideJournal();
    }

    void Start()
    {
        caseManager = CaseManager.Instance;
    }

    private void ShowPrevPage()
    {
        if(isJournalTyping || currentPageIndex <= 0) return;

        currentPageIndex--;

        DisplayPage(currentPageIndex,false);
    }

    private void ShowNextPage()
    {
        if(isJournalTyping || currentPageIndex >= GetCompletedPageCount() -1) return;
        currentPageIndex++;
        DisplayPage(currentPageIndex, false);
    }

    public void OpenJournalAfterInterrogation()
    {

        if (caseManager == null || !caseManager.hasInvestigation || !caseManager.isCurrentSuspectComplete()) return;

        currentPageIndex = System.Array.FindIndex(caseManager.CurrentCase.suspects, suspect => suspect.id == caseManager.Currentsuspect.id);

        if (currentPageIndex < 0) return;
        isJournalManuallyOpen = false;
        ShowJournal();
        DisplayPage(currentPageIndex);
        CloseButton.gameObject.SetActive(false);

    }

    private void DisplayPage(int pageindex, bool animate = true)
    {
        StopJournalAnimation();

        SuspectData suspect = caseManager.CurrentCase.suspects[pageindex];

        currentEntries = caseManager.CurrentInvestigationData.journal.Where(entry => entry.suspect_id == suspect.id).OrderBy(entry => entry.round).ToArray();

        if (currentEntries.Length != 3) return;

        if (QuestionTexts.Length != 3 || AnswerTexts.Length != 3) return;

        suspectName.text = suspect.name;

        for (int i = 0; i < currentEntries.Length; i++)
        {
            QuestionTexts[i].text = "Q. " + currentEntries[i].question;
            AnswerTexts[i].text = currentEntries[i].answer;
            QuestionTexts[i].maxVisibleCharacters = 0;
            AnswerTexts[i].maxVisibleCharacters = 0;
        }

        int totalPages = GetCompletedPageCount();

        pageNumber.text = $"{pageindex + 1}/{totalPages}";
        prevButton.gameObject.SetActive(false);
        nextButton.gameObject.SetActive(false);
        ContinueButton.gameObject.SetActive(!isJournalManuallyOpen);
        Canvas.ForceUpdateCanvases();
        journalScroll.StopMovement();
        journalScroll.verticalNormalizedPosition = 1f;
        if (animate)
        {
            StartJournalAnimation();
        }
        else
        {
            RevealAllStatements();
            FinishJournalAnimation();
        }
    }

    private int GetCompletedPageCount()
    {
        int completedPages = 0;

        foreach (SuspectData suspect in caseManager.CurrentCase.suspects)
        {
            int CompletedRounds = caseManager.CurrentInvestigationData.journal.Where(entry => entry.suspect_id == suspect.id).Select(entry => entry.round).Where(round => round >= 1 && round <= 3).Distinct().Count();

            if (CompletedRounds == 3) completedPages++;
        }

        return completedPages;
    }
    private void StopJournalAnimation()
    {
        isJournalTyping = false;
        if(journalTypewriter!=null)
        journalTypewriter.StopPlaying();
        if (delayCoroutine != null)
        {
            StopCoroutine(delayCoroutine);
            delayCoroutine = null;
        }
    }
    private void ShowJournal()
    {
        JournalCanvas.alpha = 1;
        JournalCanvas.interactable = true;
        JournalCanvas.blocksRaycasts = true;
        IsOpen = true;
    }

    public void HideJournal()
    {
        StopJournalAnimation();
        JournalCanvas.alpha = 0;
        JournalCanvas.interactable = false;
        JournalCanvas.blocksRaycasts = false;
        IsOpen = false;
    }

    private void StartJournalAnimation()
    {
        isJournalTyping = true;
        ContinueButtonText.text = "SKIP";
        currentEntryIndex = 0;
        TypeQuestion();
    }

    private void FinishJournalAnimation()
    {
        isJournalTyping = false;
        int totalPages = GetCompletedPageCount();
        prevButton.gameObject.SetActive(currentPageIndex > 0);
        nextButton.gameObject.SetActive(currentPageIndex < totalPages - 1);
        ContinueButton.gameObject.SetActive(!isJournalManuallyOpen);
        ContinueButtonText.text = totalPages == caseManager.CurrentCase.suspects.Length ? "FINISH INTERROGATION" : "CONTINUE";
    }

    private void RevealAllStatements()
    {
        for (int i = 0; i < currentEntries.Length; i++)
        {
            QuestionTexts[i].maxVisibleCharacters = int.MaxValue;
            AnswerTexts[i].maxVisibleCharacters = int.MaxValue;
        }
    }

    private void TypeQuestion()
    {
        Debug.Log("Entered TypeQuestion");

        Debug.Log("Current entries null: " + (currentEntries == null));

        Debug.Log("Typewriter null: " + (journalTypewriter == null));

        Debug.Log("QuestionTexts null: " + (QuestionTexts == null));

        Debug.Log("Current index: " + currentEntryIndex);
        if (currentEntryIndex >= currentEntries.Length)
        {
            FinishJournalAnimation();
            return;
        }
        Debug.Log("Typewriter null: " + (journalTypewriter == null));

        Debug.Log("QuestionTexts array null: " + (QuestionTexts == null));

        Debug.Log("Current entry null: " +
            (currentEntries[currentEntryIndex] == null));

        if (QuestionTexts != null)
        {
            Debug.Log("Question text null: " +
                (QuestionTexts[currentEntryIndex] == null));
        }
        journalTypewriter.Play(QuestionTexts[currentEntryIndex], "Q. " + currentEntries[currentEntryIndex].question, OnQuestionTyped);
    }

    private void OnQuestionTyped()
    {
        delayCoroutine = StartCoroutine(WaitBeforeNextStatement(TypeAnswer));
    }

    private void TypeAnswer()
    {
        journalTypewriter.Play(AnswerTexts[currentEntryIndex], currentEntries[currentEntryIndex].answer, OnAnswerTyped);
    }

    private void OnAnswerTyped()
    {
        currentEntryIndex++;

        if (currentEntryIndex >= currentEntries.Length)
        {
            FinishJournalAnimation();
            return;
        }

        delayCoroutine = StartCoroutine(WaitBeforeNextStatement(TypeQuestion));
    }
    private void OnContinueClicked()
    {
        if(isJournalManuallyOpen) return;

        if (isJournalTyping)
        {
            StopJournalAnimation();
            RevealAllStatements();
            FinishJournalAnimation();
            return;
        }

        OnContinueRequested?.Invoke();
    }

    private IEnumerator WaitBeforeNextStatement(System.Action nextAction)
    {
        yield return new WaitForSecondsRealtime(statementDelay);

        delayCoroutine = null;

        if (isJournalTyping) nextAction?.Invoke();
    }

    public void OpenJournalManually()
    {
        caseManager = CaseManager.Instance;
        if(IsOpen ||caseManager== null || !caseManager.hasInvestigation)
        {
            return;
        }

        isJournalManuallyOpen = true;

        ShowJournal();
        CloseButton.gameObject.SetActive(true);
        ContinueButton.gameObject.SetActive(false);

        int totalPages = GetCompletedPageCount();

        if(totalPages == 0)
        {
            suspectName.text = "NO RECORDED STATEMENTS";
            pageNumber.text = "0 / 0";

            foreach(TMP_Text question in QuestionTexts)
            {
                question.text = " ";
            }

            foreach(TMP_Text answer in AnswerTexts)
            {
                answer.text = " ";
            }

            prevButton.gameObject.SetActive(false);
            nextButton.gameObject.SetActive(false);

            return;
        }

        currentPageIndex = totalPages - 1;
        DisplayPage(currentPageIndex,false);
    }
}

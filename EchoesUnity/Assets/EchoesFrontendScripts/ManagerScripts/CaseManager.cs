using UnityEngine;
using UnityEngine.Jobs;

public class CaseManager : MonoBehaviour
{
    public static CaseManager Instance { get; private set; }

    public CaseData CurrentCase { get; private set; }

    public InvestigationData CurrentInvestigationData { get; private set; }

    public SolutionData FinalResult { get; private set; }

    public int CurrentSuspectIndex { get; private set; }

    public bool hasCase => CurrentCase != null;

    public bool hasInvestigation => CurrentInvestigationData != null;

    public bool isCaseClosed => FinalResult != null && !string.IsNullOrWhiteSpace(FinalResult.culprit_id);
    public bool hasPendingAnswer {get; set;}

    public bool returnToAccusation {get; set;}


    public SuspectData Currentsuspect
    {
        get
        {
            if (CurrentCase?.suspects == null) return null;

            if (CurrentSuspectIndex < 0 || CurrentSuspectIndex >= CurrentCase.suspects.Length) return null;

            return CurrentCase.suspects[CurrentSuspectIndex];
        }
    }
    void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }
        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public void OnDestroy()
    {
        if (Instance == this) Instance = null;
    }

    public void setCase(CaseData caseData)
    {
        returnToAccusation = false;
        hasPendingAnswer = false;
        if (caseData == null ||
            string.IsNullOrWhiteSpace(caseData.id) ||
            caseData.suspects == null ||
            caseData.clues == null)
        {
            Debug.Log("No case data found");
            return;
        }
        CurrentCase = caseData;
        CurrentInvestigationData = null;
        FinalResult = null;
        CurrentSuspectIndex = 0;
        Debug.Log("Case Stored: " + CurrentCase.title);
    }

    public void SetInvestigation(InvestigationData investigationData)
    {
        if (!hasCase || investigationData == null)
        {
            Debug.Log("No investigation data found");
            return;
        }

        CurrentInvestigationData = investigationData;

        if (investigationData.solution != null && !string.IsNullOrWhiteSpace(investigationData.solution.culprit_id))
        {
            SetFinalResult(investigationData.solution);
        }
    }

    public void SetFinalResult(SolutionData result)
    {
        if (!hasCase ||result == null || string.IsNullOrWhiteSpace(result.accused_id) || string.IsNullOrWhiteSpace(result.culprit_id))
        {
            Debug.Log("Result data missing");
            return;
        }

        FinalResult = result;
    }

    public bool MoveToNextSuspect()
    {
        if (!hasInvestigation || Currentsuspect == null || isCaseClosed)
        {
            return false;
        }

        if (!isCurrentSuspectComplete())
        {
            return false;
        }

        if (CurrentSuspectIndex >= CurrentCase.suspects.Length - 1)
        {
            return false;
        }

        CurrentSuspectIndex++;
        return true;
    }

    public bool isCurrentSuspectComplete()
    {
        if (Currentsuspect == null || CurrentInvestigationData?.journal == null) return false;

        int completedRounds = 0;

        foreach (JournalEntryData entry in CurrentInvestigationData.journal)
        {
            if (entry != null && entry.suspect_id == Currentsuspect.id && entry.round >= 1 && entry.round <= 3)
            {
                completedRounds |= 1 << (entry.round - 1);
            }
        }

        return completedRounds == 7;
    }

    public bool IsLastSuspect()
    {
        return Currentsuspect != null && CurrentSuspectIndex == CurrentCase.suspects.Length - 1;
    }

    public void ClearCase()
    {
        hasPendingAnswer = false;
        CurrentCase = null;
        CurrentInvestigationData = null;
        FinalResult = null;
        CurrentSuspectIndex = 0;

        Debug.Log("Case data cleared.");
    }
}

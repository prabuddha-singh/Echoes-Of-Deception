#if UNITY_EDITOR
using UnityEngine;
using UnityEditor;
using System.Collections.Generic;
using System.Linq;
using System.Xml;
using System.Runtime.InteropServices.WindowsRuntime;

public class LocalInvestigationService : MonoBehaviour
{
    public static LocalInvestigationService Instance { get; private set; }
    private const string InvestigationPath = "Assets/DevFixtures/MidnightHarborInvestigation.json";

    private LocalInvestigationData investigationData;

    private SolutionData FinalResult;
    private readonly List<JournalEntryData> journal = new();

    public bool IsInitilaized => investigationData != null;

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

    public bool Initialize(CaseData caseData)
    {
        investigationData = null;
        journal.Clear();
        FinalResult = null;

        if (caseData == null || caseData.suspects == null)
        {
            Debug.Log("Invalid case data");
            return false;
        }
        TextAsset jsonFile = AssetDatabase.LoadAssetAtPath<TextAsset>(InvestigationPath);

        if (jsonFile == null)
        {
            Debug.Log("Empty investigation data");
            return false;
        }

        LocalInvestigationData data = null;
        try
        {
            data = JsonUtility.FromJson<LocalInvestigationData>(jsonFile.text);
        }
        catch (System.Exception exception)
        {
            Debug.Log(exception.Message);
        }

        if (data == null || data.question_bank == null)
        {
            Debug.Log("Invalid investigation data");
            return false;
        }
        if (data.case_id != caseData.id)
        {
            Debug.Log("invalid case id");
            return false;
        }
        int expectedQuestions = caseData.suspects.Length * 3 * 3;

        if (data.question_bank.Length != expectedQuestions)
        {
            Debug.Log("invalid question size");
            return false;
        }

        if (data.solution == null || string.IsNullOrWhiteSpace(data.solution.culprit_id))
        {
            Debug.Log("Incomplete investigation data : no culptit id OR no final solution");
            return false;
        }
        investigationData = data;
        Debug.Log("===== LOCAL INVESTIGATION =====");
        Debug.Log("Case ID: " + investigationData.case_id);
        Debug.Log("Total Questions: " + investigationData.question_bank.Length);
        Debug.Log("Journal Entries: " + journal.Count);
        Debug.Log("Investigation initialized successfully.");

        return true;
    }

    private int GetCompletedRounds(string suspectId)
    {
        int completedRounds = journal.Where(entry => entry.suspect_id == suspectId)
                                      .Select(entry => entry.round)
                                      .Distinct()
                                      .Count();

        return completedRounds + 1;
    }

    private SuspectRoundData GetAvaialableQuestions(string suspectId)
    {
        if (!IsInitilaized) return null;

        int currentRound = GetCompletedRounds(suspectId);

        if (currentRound > 3) return null;

        QuestionData[] availableQuestions = investigationData.question_bank.Where(entry => entry.suspect_id == suspectId && entry.round == currentRound).Select(entry => new QuestionData { id = entry.id, question = entry.question }).ToArray();

        if (availableQuestions.Length != 3)
        {
            Debug.Log("Invalid amount of quesions");
            return null;
        }

        return new SuspectRoundData
        {
            round = currentRound,
            questions = availableQuestions
        };
    }

    public bool IsInvestigationComplete()
    {
        foreach(SuspectData suspect in CaseManager.Instance.CurrentCase.suspects)
        {
            for(int round = 1; round <= 3; round++)
            {
                bool completed = journal.Any(entry => entry.suspect_id == suspect.id && entry.round == round);
                if (!completed)
                {
                    return false;
                }
            }
        }

        return true;
    }

    public InvestigationData GetInvestigation()
    {
        if (!IsInitilaized) return null;

        AvailableQuestionsData available = new AvailableQuestionsData();

        foreach (SuspectData suspect in CaseManager.Instance.CurrentCase.suspects)
        {
            SuspectRoundData roundData = GetAvaialableQuestions(suspect.id);

            switch (suspect.id)
            {
                case "suspect_1":
                    available.suspect_1 = roundData;
                    break;
                case "suspect_2":
                    available.suspect_2 = roundData;
                    break;
                case "suspect_3":
                    available.suspect_3 = roundData;
                    break;
                case "suspect_4":
                    available.suspect_4 = roundData;
                    break;
                case "suspect_5":
                    available.suspect_5 = roundData;
                    break;
            }
        }

        return new InvestigationData
        {
            journal = journal.ToArray(),
            available = available,
            additional_details = investigationData.additional_details,
            solution = FinalResult
        };
    }

    public JournalEntryData Interrogate(string questionID)
    {
        if (!IsInitilaized)
        {
            Debug.LogWarning("Interrogation rejected: investigation service is not initialized.");
            return null;
        }

        if (string.IsNullOrWhiteSpace(questionID))
        {
            Debug.LogWarning("Interrogation rejected: question ID is missing.");
            return null;
        }

        if (FinalResult!= null && CaseManager.Instance.isCaseClosed)
        {
            Debug.LogWarning("Interrogation rejected: the case is closed.");
            return null;
        }

        SuspectData currentSuspect = CaseManager.Instance.Currentsuspect;

        if (currentSuspect == null)
        {
            Debug.LogWarning("Interrogation rejected: no current suspect is selected.");
            return null;
        }

        SuspectRoundData currentRound = GetAvaialableQuestions(currentSuspect.id);

        if (currentRound == null)
        {
            Debug.LogWarning("Interrogation rejected: no available question round for suspect " + currentSuspect.id + ".");
            return null;
        }

        bool isAvailable = currentRound.questions.Any(question => question.id == questionID);

        if (!isAvailable)
        {
            Debug.LogWarning("Interrogation rejected: question " + questionID + " is not available in round " + currentRound.round + " for suspect " + currentSuspect.id + ".");
            return null;
        }

        JournalEntryData selectedEntry = investigationData.question_bank.FirstOrDefault(entry => entry.id == questionID && entry.suspect_id == currentSuspect.id && entry.round == currentRound.round);

        if(selectedEntry == null)
        {
            Debug.LogWarning("Interrogation rejected: question " + questionID + " was not found in the investigation question bank.");
            return null;
        }

        JournalEntryData journalEntry = new JournalEntryData
        {
            suspect_id = selectedEntry.suspect_id,
            round = selectedEntry.round,
            id = selectedEntry.id,
            question = selectedEntry.question,
            answer = selectedEntry.answer,
            emotion = selectedEntry.emotion
        };
        
        journal.Add(journalEntry);

        Debug.Log("Interrogation succeeded: suspect " + journalEntry.suspect_id +
                  ", round " + journalEntry.round +
                  ", question " + journalEntry.id);

        return journalEntry;
    }

    public SolutionData Accuse(string suspectID)
    {
        if (!IsInitilaized)
        {
            Debug.Log("Investigation data not initialized");
            return null;
        }
        if(FinalResult != null && CaseManager.Instance.isCaseClosed)
        {
            Debug.Log("case not over");
            return null;
        }
        if (string.IsNullOrWhiteSpace(suspectID))
        {
            Debug.Log("Suspect id is invalid");
            return null;
        }
        if (!IsInvestigationComplete())
        {
            Debug.Log("Investigation pending");
            return null;
        }

        bool suspectExists = journal.Any(entry => entry.suspect_id == suspectID);

        if (!suspectExists)
        {
            Debug.Log("suspect not found");
            return null;
        }
        
        SolutionData solution = investigationData.solution;

        FinalResult = new SolutionData
        {
           accused_id = suspectID,
           correct = suspectID == solution.culprit_id,
           explanation = solution.explanation,
           evidence_ids = solution.evidence_ids?.ToArray(),
           actual_sequence = solution.actual_sequence,
           culprit_id = solution.culprit_id 
        };

        return FinalResult;

    }
}
#endif
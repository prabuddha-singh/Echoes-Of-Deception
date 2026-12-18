using UnityEngine;

public class CaseDataTest : MonoBehaviour
{
    [Header("Development JSON Files")]
    [SerializeField] private TextAsset caseJson;
    [SerializeField] private TextAsset investigationJson;

    private void Start()
    {
        TestCaseData();
    }

    private void TestCaseData()
    {
        if (caseJson == null || investigationJson == null)
        {
            Debug.LogError("JSON files are missing.");
            return;
        }

        if (CaseManager.Instance == null)
        {
            Debug.LogError("CaseManager not found.");
            return;
        }

        CaseData caseData =
            JsonUtility.FromJson<CaseData>(caseJson.text);

        InvestigationData investigationData =
            JsonUtility.FromJson<InvestigationData>(
                investigationJson.text
            );

        if (caseData == null || investigationData == null)
        {
            Debug.LogError("JSON deserialization failed.");
            return;
        }

        CaseManager manager = CaseManager.Instance;

        manager.setCase(caseData);

        if (manager.CurrentCase != caseData)
        {
            Debug.LogError("Case was rejected by CaseManager.");
            return;
        }

        manager.SetInvestigation(investigationData);

        Debug.Log("===== CASE DATA =====");

        Debug.Log("Case ID: " + manager.CurrentCase.id);
        Debug.Log("Title: " + manager.CurrentCase.title);
        Debug.Log("Victim: " + manager.CurrentCase.victim.name);
        Debug.Log("Suspects: " + manager.CurrentCase.suspects.Length);
        Debug.Log("Evidence: " + manager.CurrentCase.clues.Length);

        Debug.Log("===== CURRENT SUSPECT =====");

        SuspectData suspect = manager.Currentsuspect;

        Debug.Log("ID: " + suspect.id);
        Debug.Log("Name: " + suspect.name);
        Debug.Log("Image ID: " + suspect.image_id);

        Debug.Log("===== INVESTIGATION DATA =====");

        InvestigationData investigation =
            manager.CurrentInvestigationData;

        SuspectRoundData currentRound =
            investigation.available.GetRound(suspect.id);

        if (currentRound == null || currentRound.questions == null)
        {
            Debug.LogError("Current round data missing.");
            return;
        }

        Debug.Log("Current Round: " + currentRound.round);

        Debug.Log(
            "Available Questions: " +
            currentRound.questions.Length
        );

        foreach (QuestionData question in currentRound.questions)
        {
            Debug.Log(question.id + " - " + question.question);
        }

        Debug.Log("===== JOURNAL =====");

        Debug.Log("Journal Entries: " + investigation.journal.Length);

        foreach (JournalEntryData entry in investigation.journal)
        {
            Debug.Log("Question: " + entry.question);
            Debug.Log("Answer: " + entry.answer);
            Debug.Log("Emotion: " + entry.emotion);
        }

        Debug.Log("===== ADDITIONAL DETAILS =====");

        Debug.Log(
            investigation.additional_details.GetDetails(suspect.id)
        );

        Debug.Log("===== PROGRESSION =====");

        Debug.Log(
            "Suspect Complete: " +
            manager.isCurrentSuspectComplete()
        );

        Debug.Log(
            "Last Suspect: " +
            manager.IsLastSuspect()
        );

        Debug.Log(
            "Case Closed: " +
            manager.isCaseClosed
        );

        TestSuspectProgression();
    }

    private void TestSuspectProgression()
    {
        CaseManager manager = CaseManager.Instance;

        InvestigationData investigation =
            manager.CurrentInvestigationData;

        Debug.Log("===== PROGRESSION TEST =====");

        // Attempt to advance before completing all rounds.

        Debug.Log("Early progression: " +
            manager.MoveToNextSuspect());

        // Simulate duplicate round entries.

        investigation.journal = new JournalEntryData[]
        {
        new JournalEntryData
        {
            suspect_id = "suspect_1",
            round = 1
        },
        new JournalEntryData
        {
            suspect_id = "suspect_1",
            round = 1
        },
        new JournalEntryData
        {
            suspect_id = "suspect_1",
            round = 2
        }
        };

        Debug.Log("Duplicate round completion: " +
            manager.isCurrentSuspectComplete());

        // Replace the duplicate with a valid third round.

        investigation.journal[1].round = 3;

        Debug.Log("Valid round completion: " +
            manager.isCurrentSuspectComplete());

        // Attempt to advance after completing all rounds.

        Debug.Log("Advance to next suspect: " +
            manager.MoveToNextSuspect());

        Debug.Log("Current suspect index: " +
            manager.CurrentSuspectIndex);

        Debug.Log("Current suspect ID: " +
            manager.Currentsuspect.id);

        Debug.Log("New suspect complete: " +
            manager.isCurrentSuspectComplete());

        Debug.Log("Is last suspect: " +
            manager.IsLastSuspect());
    }
}
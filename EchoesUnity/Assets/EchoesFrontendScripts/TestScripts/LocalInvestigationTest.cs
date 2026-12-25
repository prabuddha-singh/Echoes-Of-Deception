#if UNITY_EDITOR

using UnityEngine;
using System.Linq;

public class LocalInvestigationTest : MonoBehaviour
{
    [SerializeField] private TextAsset developmentCase;

    private void Start()
    {
        if (developmentCase == null)
        {
            Debug.LogError("Development case missing.");
            return;
        }

        CaseData caseData =
            JsonUtility.FromJson<CaseData>(developmentCase.text);

        if (caseData == null)
        {
            Debug.LogError("Case parsing failed.");
            return;
        }

        CaseManager.Instance.setCase(caseData);

        bool initialized = LocalInvestigationService.Instance.Initialize(caseData);

        Debug.Log("Initialization Status: " + initialized);

        if (!initialized)
            return;

        InvestigationData state =
            LocalInvestigationService.Instance.GetInvestigation();

        if (state == null)
            return;

        CaseManager.Instance.SetInvestigation(state);
        Debug.Log("===== PREMATURE ACCUSATION =====");

        TestAccusation("suspect_1");

        Debug.Log("===== SUSPECT 1: HAROLD =====");

        TestInterrogation("s1r1q2");
        TestInterrogation("s1r2q1");
        TestInterrogation("s1r3q3");

        TestSuspectAdvancement();


        Debug.Log("===== SUSPECT 2: VICTOR =====");

        TestInterrogation("s2r1q1");
        TestInterrogation("s2r2q3");
        TestInterrogation("s2r3q2");

        TestSuspectAdvancement();


        Debug.Log("===== SUSPECT 3: CLARA =====");

        TestInterrogation("s3r1q2");
        TestInterrogation("s3r2q3");
        TestInterrogation("s3r3q1");


        Debug.Log("===== FINAL SUSPECT ADVANCEMENT TEST =====");

        TestSuspectAdvancement();


        Debug.Log("===== FINAL INVESTIGATION STATUS =====");

        CaseManager manager = CaseManager.Instance;

        Debug.Log("Current Suspect: " +
            manager.Currentsuspect.name);

        Debug.Log("Current Suspect Index: " +
            manager.CurrentSuspectIndex);

        Debug.Log("Last Suspect: " +
            manager.IsLastSuspect());

        Debug.Log("Current Suspect Complete: " +
            manager.isCurrentSuspectComplete());

        Debug.Log("Total Journal Entries: " +
            manager.CurrentInvestigationData.journal.Length);

        Debug.Log("Solution Hidden: " +
            (manager.CurrentInvestigationData.solution == null));

        Debug.Log("Case Closed: " +
            manager.isCaseClosed);

        foreach (SuspectData suspect in manager.CurrentCase.suspects)
        {
            bool questionsRemaining =
                manager.CurrentInvestigationData.available.GetRound(suspect.id)
                != null;

            Debug.Log(suspect.name +
                " Questions Remaining: " + questionsRemaining);
        }

        TestCompleteJournal();

        Debug.Log("===== INVALID SUSPECT =====");

        TestAccusation("suspect_99");


        Debug.Log("===== CORRECT ACCUSATION =====");

        TestAccusation("suspect_1");


        Debug.Log("===== REPEATED ACCUSATION =====");

        TestAccusation("suspect_3");


        Debug.Log("===== POST-CLOSURE INTERROGATION =====");

        TestInterrogation("s3r3q2");
    }
    private void TestInterrogation(string questionId)
    {
        Debug.Log("===== INTERROGATION TEST =====");

        JournalEntryData response =
            LocalInvestigationService.Instance.Interrogate(questionId);

        if (response == null)
        {
            Debug.LogWarning("Interrogation rejected.");
            return;
        }

        Debug.Log("Suspect ID: " + response.suspect_id);
        Debug.Log("Round: " + response.round);
        Debug.Log("Question: " + response.question);
        Debug.Log("Answer: " + response.answer);
        Debug.Log("Emotion: " + response.emotion);

        InvestigationData updatedState =
            LocalInvestigationService.Instance.GetInvestigation();

        CaseManager.Instance.SetInvestigation(updatedState);

        Debug.Log("===== UPDATED INVESTIGATION =====");

        Debug.Log("Journal Entries: " + updatedState.journal.Length);

        SuspectRoundData nextRound =
            updatedState.available.GetRound(response.suspect_id);

        if (nextRound != null)
        {
            Debug.Log("Next Round: " + nextRound.round);

            foreach (QuestionData question in nextRound.questions)
            {
                Debug.Log(question.id + " - " + question.question);
            }
        }
        else
        {
            Debug.Log("No remaining questions for this suspect.");
        }

        Debug.Log("Suspect Complete: " +
            CaseManager.Instance.isCurrentSuspectComplete());

        Debug.Log("Solution Hidden: " +
            (updatedState.solution == null));
    }

    private void TestSuspectAdvancement()
    {
        Debug.Log("===== SUSPECT ADVANCEMENT =====");

        CaseManager manager = CaseManager.Instance;

        Debug.Log("Previous Suspect: " +
            manager.Currentsuspect.name);

        bool advanced = manager.MoveToNextSuspect();

        Debug.Log("Advancement Successful: " + advanced);

        if (!advanced)
            return;

        Debug.Log("Current Suspect: " +
            manager.Currentsuspect.name);

        Debug.Log("Current Suspect Index: " +
            manager.CurrentSuspectIndex);

        Debug.Log("Suspect Complete: " +
            manager.isCurrentSuspectComplete());

        Debug.Log("Last Suspect: " +
            manager.IsLastSuspect());

        Debug.Log("Preserved Journal Entries: " +
            manager.CurrentInvestigationData.journal.Length);

        SuspectRoundData roundData =
            manager.CurrentInvestigationData.available.GetRound(
                manager.Currentsuspect.id);

        if (roundData != null)
        {
            Debug.Log("Starting Round: " + roundData.round);

            Debug.Log("Available Questions: " +
                roundData.questions.Length);
        }
        else
        {
            Debug.LogError("Missing questions for new suspect.");
        }
    }
    private void TestCompleteJournal()
    {
        Debug.Log("===== COMPLETE JOURNAL =====");

        CaseManager manager = CaseManager.Instance;

        JournalEntryData[] journal =
            manager.CurrentInvestigationData.journal;

        foreach (SuspectData suspect in manager.CurrentCase.suspects)
        {
            Debug.Log("===== " + suspect.name + " =====");

            JournalEntryData[] suspectEntries = journal
                .Where(entry => entry.suspect_id == suspect.id)
                .OrderBy(entry => entry.round)
                .ToArray();

            Debug.Log("Total Statements: " + suspectEntries.Length);

            foreach (JournalEntryData entry in suspectEntries)
            {
                Debug.Log("Round: " + entry.round);
                Debug.Log("Question: " + entry.question);
                Debug.Log("Answer: " + entry.answer);
                Debug.Log("Emotion: " + entry.emotion);
            }
        }

        Debug.Log("Total Journal Entries: " + journal.Length);
    }

    private void TestAccusation(string suspectId)
    {
        Debug.Log("===== ACCUSATION TEST =====");

        LocalInvestigationService service =
            LocalInvestigationService.Instance;

        Debug.Log("Investigation Complete: " +
            service.IsInvestigationComplete());

        SolutionData result = service.Accuse(suspectId);

        if (result == null)
        {
            Debug.LogWarning("Accusation rejected.");
            return;
        }

        InvestigationData updatedState =
            service.GetInvestigation();

        CaseManager.Instance.SetInvestigation(updatedState);

        Debug.Log("Accused ID: " + result.accused_id);
        Debug.Log("Correct: " + result.correct);
        Debug.Log("Actual Culprit: " + result.culprit_id);

        Debug.Log("Explanation: " + result.explanation);

        Debug.Log("Actual Sequence: " + result.actual_sequence);

        Debug.Log("===== SUPPORTING EVIDENCE =====");

        foreach (string evidenceId in result.evidence_ids)
        {
            ClueData clue = CaseManager.Instance.CurrentCase.clues
                .FirstOrDefault(item => item.id == evidenceId);

            if (clue != null)
            {
                Debug.Log(clue.id + " - " + clue.name);
            }
        }

        Debug.Log("===== FINAL VERDICT =====");

        Debug.Log(result.correct ? "VICTORY" : "DEFEAT");

        Debug.Log("Case Closed: " +
            CaseManager.Instance.isCaseClosed);

        Debug.Log("Journal Entries Preserved: " +
            CaseManager.Instance.CurrentInvestigationData.journal.Length);
    }
}

#endif
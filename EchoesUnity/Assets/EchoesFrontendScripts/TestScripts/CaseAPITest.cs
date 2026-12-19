using System;
using UnityEngine;

public class CaseApiTest : MonoBehaviour
{
    [SerializeField]
    private TextAsset developmentCase;

    private async void Start()
    {
        try
        {
            if (developmentCase == null)
            {
                Debug.LogError("Development case missing.");
                return;
            }

            CaseAPIService api = CaseAPIService.Instance;

            if (api == null || CaseManager.Instance == null)
            {
                Debug.LogError("Required services missing.");
                return;
            }

            Debug.Log("Checking backend connection...");

            bool connected = await api.CheckHealthAsyc();

            if (!this)
                return;

            if (!connected)
            {
                Debug.LogError("Backend unavailable.");
                return;
            }

            Debug.Log("Backend connected successfully.");

            CaseData localCase =
                JsonUtility.FromJson<CaseData>(
                    developmentCase.text
                );

            Debug.Log("Requesting case from Django...");

            CaseData serverCase =
                await api.GetCaseAsync(localCase.id);

            if (!this)
                return;

            CaseManager.Instance.setCase(serverCase);

            if (CaseManager.Instance.CurrentCase != serverCase)
            {
                Debug.LogError("CaseManager rejected the case.");
                return;
            }

            Debug.Log("===== SERVER CASE =====");

            Debug.Log("Case ID: " + serverCase.id);
            Debug.Log("Title: " + serverCase.title);
            Debug.Log("Victim: " + serverCase.victim.name);
            Debug.Log("Suspects: " + serverCase.suspects.Length);
            Debug.Log("Evidence: " + serverCase.clues.Length);

            Debug.Log("NETWORK RETRIEVAL SUCCESSFUL");

            Debug.Log("===== COOKIE TEST =====");

            Debug.Log("Session Available: " + api.hasSession);

            Debug.Log("CSRF Available: " + api.hasCSRFToken);

            Debug.Log("===== INVESTIGATION TEST =====");

            InvestigationData investigation =
                await api.GenerateInvestigationAsync(serverCase.id);

            if (!this)
                return;

            CaseManager.Instance.SetInvestigation(investigation);

            Debug.Log("Investigation retrieved successfully.");

            Debug.Log("Journal entries: " +
                investigation.journal.Length);

            SuspectData currentSuspect =
                CaseManager.Instance.Currentsuspect;

            SuspectRoundData currentRound =
                investigation.available.GetRound(currentSuspect.id);

            if (currentRound?.questions != null)
            {
                Debug.Log("Current suspect: " + currentSuspect.name);

                Debug.Log("Current round: " + currentRound.round);

                foreach (QuestionData question in currentRound.questions)
                {
                    Debug.Log(question.id + " - " + question.question);
                }
            }

            Debug.Log("Case closed: " +
                CaseManager.Instance.isCaseClosed);
        }
        catch (Exception exception)
        {
            Debug.LogError(
                "API Test Failed: " + exception.Message
            );
        }
    }
}
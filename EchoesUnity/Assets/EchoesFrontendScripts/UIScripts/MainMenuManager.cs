using System;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

public class MainMenuManager : MonoBehaviour
{
    [SerializeField] private Button newCaseButton;
    private bool isGenerating;

    public async void StartGame()
    {
        if (isGenerating) return;

        var api = CaseAPIService.Instance;
        var manager = CaseManager.Instance;
        if (api == null || manager == null)
        {
            Debug.LogError("New Case requires CaseAPIService and CaseManager.");
            return;
        }

        isGenerating = true;
        if (newCaseButton != null) newCaseButton.interactable = false;
        try
        {
            if (api.PendingCaseId == null)
                await api.GenerateCaseAsync();

            if (!this || !api || !manager) return;
            var data = await api.GetCaseAsync(api.PendingCaseId);
            if (!this || !api || !manager) return;
            var state = await api.GetPlayableStateAsync(data);
            if (!this || !api || !manager) return;

            manager.setCase(data);
            manager.SetInvestigation(state);
            if (manager.CurrentCase != data || manager.CurrentInvestigationData != state)
                throw new InvalidOperationException("Case initialization failed.");

            api.MarkLive(data);
            SceneManager.LoadScene("CaseIntroduction");
        }
        catch (Exception error)
        {
            string message = api != null && api.PendingCaseId != null
                ? "Case saved. Select New Case to retry retrieval in this session."
                : "Generation could not be confirmed. No automatic retry.";
            Debug.LogError($"{message} ({error.GetType().Name})");
            isGenerating = false;
            if (newCaseButton != null) newCaseButton.interactable = true;
        }
    }

    public void ContinueGame()
    {
        if (!isGenerating) Debug.Log("Continue");
    }

    public void Help()
    {
        if (!isGenerating) Debug.Log("Help");
    }

    public void Quit()
    {
        Application.Quit();
    }
}

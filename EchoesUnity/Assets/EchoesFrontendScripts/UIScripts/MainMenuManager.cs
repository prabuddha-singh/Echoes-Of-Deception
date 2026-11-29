
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.Networking;
using UnityEngine.UI;
using System.Collections;
using System.Text;

public class MainMenuManager : MonoBehaviour
{
    private const string API_URL ="http://127.0.0.1:8000/api/cases/generate/";

    [SerializeField] private Button newCaseButton;

    private bool isGenerating = false;

    public void StartGame()
    {
        if (isGenerating)
            return;

        StartCoroutine(GenerateCase());
    }

    private IEnumerator GenerateCase()
    {
        isGenerating = true;

        if (newCaseButton != null) newCaseButton.interactable = false;

        Debug.Log("Generating new case...");

        using (UnityWebRequest request =new UnityWebRequest(API_URL, "POST")){

            byte[] body = Encoding.UTF8.GetBytes("{}");

            request.uploadHandler = new UploadHandlerRaw(body);
            request.downloadHandler = new DownloadHandlerBuffer();

            request.SetRequestHeader("Content-Type", "application/json");

            yield return request.SendWebRequest();

            if (request.result == UnityWebRequest.Result.Success)
            {
                string response = request.downloadHandler.text;

                CaseData generatedCase = JsonUtility.FromJson<CaseData>(response);

                if (generatedCase == null ||string.IsNullOrEmpty(generatedCase.title))
                {
                    Debug.LogError("Invalid case data received.");
                    isGenerating = false;

                    if (newCaseButton != null)newCaseButton.interactable = true;

                    yield break;
                }

                if (CaseManager.Instance == null)
                {
                    Debug.LogError("CaseManager instance not found!");
                    isGenerating = false;

                    if (newCaseButton != null)newCaseButton.interactable = true;

                    yield break;
                }

                CaseManager.Instance.setCase(generatedCase);

                Debug.Log("Case generated: " + generatedCase.title);

                SceneManager.LoadScene("CaseIntroduction");
            }
            else
            {
                Debug.LogError("Case generation failed: " + request.error);
                Debug.LogError("Server response: " + request.downloadHandler.text);

                isGenerating = false;

                if (newCaseButton != null) newCaseButton.interactable = true;
            }
        }
    }

    public void ContinueGame()
    {
        Debug.Log("Continue");
    }

    public void Help()
    {
        Debug.Log("Help");
    }

    public void Quit()
    {
        Application.Quit();
    }
}

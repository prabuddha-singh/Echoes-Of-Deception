using UnityEngine;
using System.Collections;
using UnityEngine.Networking;
using System.Text;
using UnityEditor.Compilation;
using UnityEngine.SceneManagement;

public class CaseGenerationTest : MonoBehaviour
{
    private const string API_URL = "http://127.0.0.1:8000/api/cases/generate/";

    void Start()
    {
        StartCoroutine(GenerateCase());
    }

    private IEnumerator GenerateCase()
    {
        Debug.Log("Generating new case");
        using (UnityWebRequest request = new UnityWebRequest(API_URL, "POST"))
        {
            byte[] Body = Encoding.UTF8.GetBytes("{}");

            request.uploadHandler = new UploadHandlerRaw(Body);
            request.downloadHandler = new DownloadHandlerBuffer();

            request.SetRequestHeader("Content-Type", "application/json");


            yield return request.SendWebRequest();

            if (request.result == UnityWebRequest.Result.Success)
            {
                Debug.Log("Case genearation successful");
                string response = request.downloadHandler.text;

                CaseData generatedCase = JsonUtility.FromJson<CaseData>(response);
                CaseManager.Instance.setCase(generatedCase);

                CaseData currentCase = CaseManager.Instance.CurrentCase;

                Debug.Log("Case: " + currentCase.title);
                Debug.Log("Suspect Count: " + currentCase.suspects.Length);
                Debug.Log("Clue Count: " + currentCase.clues.Length);

                SceneManager.LoadScene("CasePersistanceTest");

                foreach (SuspectData suspects in generatedCase.suspects)
                {
                    Debug.Log("Suspect: " + suspects.name);
                    Debug.Log("Alibi: " + suspects.alibi);
                }

                foreach (ClueData clues in generatedCase.clues)
                {
                    Debug.Log("Clue: " + clues.name);
                    Debug.Log("Location: " + clues.location);
                }
            }
            else
            {
                Debug.LogError("Case generation failed" + request.error);
                Debug.LogError("Server response" + request.downloadHandler.text);
            }
        }
    }
}

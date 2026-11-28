using UnityEngine;
using UnityEngine.SceneManagement;

public class MainMenuManager : MonoBehaviour
{
    public void StartGame()
    {
        SceneManager.LoadScene("CaseIntroduction");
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

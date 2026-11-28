using UnityEngine;

public class PersistenceTest : MonoBehaviour
{
    void Start()
    {
        if (CaseManager.Instance == null)
        {
            Debug.LogError("CaseManager was destroyed!");
            return;
        }

        if (CaseManager.Instance.CurrentCase == null)
        {
            Debug.LogError("No case data found!");
            return;
        }

        Debug.Log("Case successfully persisted!");
        Debug.Log(CaseManager.Instance.CurrentCase.title);
    }
}

using UnityEngine;
using UnityEngine.UI;
using System.Collections;

public class CaseFileOpeningController : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private Animator caseFileAnimator;
    [SerializeField] private Button openFileButton;
    [SerializeField] private CanvasGroup closedFile;
    [SerializeField] private CanvasGroup openFile;
    [SerializeField] private CanvasGroup overviewPanel;
    [SerializeField] private CaseFileNavigation caseFileNavigation;

    private bool isOpening;

    private void Start()
    {
        openFileButton.onClick.AddListener(OpenFile);
    }

    private void OpenFile()
    {
        if (isOpening)
            return;

        isOpening = true;
        openFileButton.gameObject.SetActive(false);

        caseFileAnimator.SetTrigger("OpenFile");

        StartCoroutine(WaitForOpeningAnimation());
    }

    private IEnumerator WaitForOpeningAnimation()
    {
        yield return new WaitForSeconds(1f);

        closedFile.interactable = false;
        closedFile.blocksRaycasts = false;

        openFile.interactable = true;
        openFile.blocksRaycasts = true;

        overviewPanel.alpha = 1;
        overviewPanel.interactable = true;
        overviewPanel.blocksRaycasts = true;

        caseFileNavigation.EnableNavigation();
    }
}

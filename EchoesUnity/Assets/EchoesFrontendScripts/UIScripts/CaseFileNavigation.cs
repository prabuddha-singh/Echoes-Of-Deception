using Unity.VisualScripting;
using UnityEngine;
using UnityEngine.UI;

public class CaseFileNavigation : MonoBehaviour
{
    [Header("Panels")]
    [SerializeField] private CanvasGroup overViewPanel;
    [SerializeField] private CanvasGroup evidencePanel;
    [SerializeField] private CanvasGroup suspectPanel;

    [Header("Navigation Buttons")]
    [SerializeField] private Button nextButton;
    [SerializeField] private Button prevButton;
    [SerializeField] private Button continueInvestigationButton;

    private const int MAX_PAGE=2;
    private int currentPage;

    void Start()
    {
        SetPage(0);
    }

    public void Next()
    {
        if(currentPage < MAX_PAGE) SetPage(currentPage+1);
    }

    public void Previous()
    {
        if(currentPage > 0) SetPage(currentPage-1);
    }

    private void SetPage(int page)
    {
        currentPage = page;

        SetPanel(overViewPanel,currentPage == 0);
        SetPanel(evidencePanel,currentPage == 1);
        SetPanel(suspectPanel, currentPage == 2);

        nextButton.gameObject.SetActive(currentPage < MAX_PAGE);
        prevButton.gameObject.SetActive(currentPage > 0);
        continueInvestigationButton.gameObject.SetActive(currentPage == MAX_PAGE);
    }

    private void SetPanel(CanvasGroup panel, bool visible)
    {
        panel.alpha = visible? 1: 0;
        panel.interactable = visible;
        panel.blocksRaycasts = visible;
    }

}

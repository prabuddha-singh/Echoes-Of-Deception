using System.Collections;
using UnityEngine;
using UnityEngine.UI;
using TMPro;

public class AccusationUIController : MonoBehaviour
{
    [Header("Image library")]
    [SerializeField] private CaseImageLibrary imageLibrary;

    [Header("Suspect Container")]
    [SerializeField] private Transform suspectContainer;
    [SerializeField] private SuspectCard suspectCardPrefab;

    [Header("Enlarged accusation canvas")]
    [SerializeField] private CanvasGroup enlargementCanvas;
    [SerializeField] private TMP_Text enlargedName;
    [SerializeField] private Image enlargedPortrait;

    [Header("Navigation")]
    [SerializeField] private Button ReturnButton;
    [SerializeField] private Button AccuseButton;

    [Header("SelectionPanel")]
    [SerializeField] private CanvasGroup selectionPanel;


    private SuspectData selectedSuspect;

    private CaseManager caseManager;

    void Awake()
    {
        CloseEnlargedPanel();
        ReturnButton.onClick.AddListener(CloseEnlargedPanel);
    }

    private IEnumerator Start()
    {
       yield return null;

       caseManager = CaseManager.Instance;

       if(caseManager == null || !caseManager.hasCase) yield break;

       PopulateSuspects();
    }

    private void PopulateSuspects()
    {
        foreach(SuspectData suspect in caseManager.CurrentCase.suspects)
        {
            SuspectCard card = Instantiate(suspectCardPrefab,suspectContainer);

            Sprite portrait = imageLibrary.GetSuspectImage(suspect.image_id);

            card.Initialize(suspect,portrait,OnSuspectSelected);
        }
    }

    private void OnSuspectSelected(SuspectData suspect)
    {
        selectedSuspect = suspect;
        enlargedPortrait.sprite = imageLibrary.GetSuspectImage(suspect.image_id);
        enlargedName.text=suspect.name;

        enlargementCanvas.alpha=1;
        enlargementCanvas.interactable=true;
        enlargementCanvas.blocksRaycasts=true;

        selectionPanel.blocksRaycasts=false;
        selectionPanel.interactable=false;
    }

    private void CloseEnlargedPanel()
    {
        enlargementCanvas.alpha=0;
        enlargementCanvas.blocksRaycasts=false;
        enlargementCanvas.interactable=false;

        selectionPanel.interactable=true;
        selectionPanel.blocksRaycasts=true;

        selectedSuspect=null;
    }

    public void OpencaseFile()
    {
        UnityEngine.SceneManagement.SceneManager.LoadScene("CaseIntroduction");
    }
}

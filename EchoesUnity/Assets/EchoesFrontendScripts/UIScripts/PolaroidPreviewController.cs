
using Unity.VisualScripting;
using UnityEngine;
using UnityEngine.UI;

public class PolaroidPreviewController : MonoBehaviour
{
    [Header("Polaroid Buttons")]
    [SerializeField] private Button victimButton;
    [SerializeField] private Button evidenceOverviewButton;
    [SerializeField] private Button suspectOverviewButton;
    [SerializeField] private Button EvidenceButton;
    [SerializeField] private Button SuspectButton;

    [Header("Polaroid Photos")]
    [SerializeField] private Image victimPhoto;
    [SerializeField] private Image evidenceOverviewPhoto;
    [SerializeField] private Image suspectOverviewPhoto;
    [SerializeField] private Image EvidencePhoto;
    [SerializeField] private Image SuspectPhoto;

    [Header("Preview")]
    [SerializeField] private GameObject previewPanel;
    [SerializeField] private CanvasGroup previewCanvasGroup;
    [SerializeField] private Image enlargedPhoto;
    [SerializeField] private Button closeButton;

    [Header("Reference")]
    [SerializeField] private EvidenceDisplayController evidenceController;

    private void Start()
    {
        Debug.Log("Started");
        victimButton.onClick.AddListener(() => ShowPhoto(victimPhoto));
        evidenceOverviewButton.onClick.AddListener(() => ShowPhoto(evidenceOverviewPhoto));
        suspectOverviewButton.onClick.AddListener(() => ShowPhoto(suspectOverviewPhoto));
        EvidenceButton.onClick.AddListener(() => ShowPhoto(EvidencePhoto));
        SuspectButton.onClick.AddListener(() => ShowPhoto(SuspectPhoto));

        closeButton.onClick.AddListener(ClosePreview);
        Debug.Log("Listeners assigned");

        previewPanel.SetActive(false);
    }

    private void ShowPhoto(Image source)
    {
        if (source == null)
            return;

        Sprite selectedSprite;

        if (source == EvidencePhoto)
        {
            selectedSprite = evidenceController.CurrentEvidenceImage;
        }
        else
        {
            selectedSprite = source.sprite;
        }

        if (selectedSprite == null)
            return;

        enlargedPhoto.sprite = selectedSprite;
        previewPanel.SetActive(true);

        previewCanvasGroup.alpha = 1;
        previewCanvasGroup.interactable = true;
        previewCanvasGroup.blocksRaycasts = true;
    }

    private void ClosePreview()
    {
        previewPanel.SetActive(false);
    }
}

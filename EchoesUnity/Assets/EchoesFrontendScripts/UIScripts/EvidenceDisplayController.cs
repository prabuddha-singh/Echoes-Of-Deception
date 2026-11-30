
using UnityEngine;
using UnityEngine.UI;
using TMPro;
using System;

[Serializable]
public class EvidenceEntry
{
    public string id;
    public string name;
    public string location;
    [TextArea(2, 3)] public string description;
    [TextArea(2, 3)] public string observation;
    [TextArea(2, 3)] public string relevance;
    public Sprite image;
}

public class EvidenceDisplayController : MonoBehaviour
{
    [Header("Temporary Evidence Data")]
    [SerializeField] private EvidenceEntry[] evidenceItems;

    [Header("Evidence UI")]
    [SerializeField] private Image evidencePhoto;
    [SerializeField] private TMP_Text evidenceTitle;
    [SerializeField] private TMP_Text evidenceLocation;
    [SerializeField] private TMP_Text evidenceDescription;
    [SerializeField] private TMP_Text evidenceObservation;
    [SerializeField] private TMP_Text evidenceRelevance;

    private int currentEvidenceIndex;

    public int EvidenceCount => evidenceItems.Length;
    public Sprite CurrentEvidenceImage => evidenceItems[currentEvidenceIndex].image;
    private void Start()
    {
        if (evidenceItems == null || evidenceItems.Length == 0)
            return;

        DisplayEvidence(0);
    }

    public void DisplayEvidence(int index)
    {
        if (index < 0 || index >= evidenceItems.Length)
            return;

        currentEvidenceIndex = index;

        EvidenceEntry item = evidenceItems[index];

        evidencePhoto.sprite = item.image;
        evidenceTitle.text = item.name;
        evidenceLocation.text = "Location: " + item.location;
        evidenceDescription.text = item.description;
        evidenceObservation.text = item.observation;
        evidenceRelevance.text = item.relevance;
    }

    public void NextEvidence()
    {
        if (currentEvidenceIndex < evidenceItems.Length - 1)
            DisplayEvidence(currentEvidenceIndex + 1);
    }

    public void PreviousEvidence()
    {
        if (currentEvidenceIndex > 0)
            DisplayEvidence(currentEvidenceIndex - 1);
    }
}

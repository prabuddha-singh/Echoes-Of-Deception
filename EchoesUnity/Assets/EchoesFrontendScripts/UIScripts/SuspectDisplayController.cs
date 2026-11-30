using UnityEngine;
using UnityEngine.UI;
using TMPro;

public class SuspectDisplayController : MonoBehaviour
{
    [Header("Temporary Suspect Data")]
    [SerializeField] private SuspectData[] suspects;

    [Header("Suspect UI")]
    [SerializeField] private Image suspectPhoto;
    [SerializeField] private TMP_Text suspectName;
    [SerializeField] private TMP_Text suspectProfile;
    [SerializeField] private TMP_Text suspectAlibi;
    [SerializeField] private TMP_Text suspectAdditionalDetails;

    private int currentSuspectIndex;

    public int SuspectCount => suspects == null ? 0 : suspects.Length;

    public Sprite CurrentSuspectImage => suspects[currentSuspectIndex].image;

    private void Start()
    {
        if (SuspectCount > 0) DisplaySuspect(0);
    }

    public void DisplaySuspect(int index)
    {
        if (index < 0 || index >= SuspectCount)
            return;

        currentSuspectIndex = index;

        SuspectData suspect = suspects[index];

        suspectPhoto.sprite = suspect.image;
        suspectName.text = suspect.name;
        suspectProfile.text = suspect.profile;
        suspectAlibi.text = suspect.alibi;
        suspectAdditionalDetails.text = "";
    }
}

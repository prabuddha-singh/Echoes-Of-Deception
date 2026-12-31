using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class SuspectCard : MonoBehaviour
{
    [SerializeField] private Image suspectPortrait;
    [SerializeField] private TMP_Text suspectName;
    [SerializeField] private Button SuspectButton;

    public void Initialize(SuspectData suspect, Sprite portrait, Action<SuspectData> OnSeelcted)
    {
        suspectPortrait.sprite = portrait;
        suspectName.text = suspect.name;
        SuspectButton.onClick.AddListener(()=>OnSeelcted(suspect));
    }
}

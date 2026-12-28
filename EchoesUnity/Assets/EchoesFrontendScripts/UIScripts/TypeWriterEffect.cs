using System;
using System.Collections;
using TMPro;
using UnityEngine;

public class TypeWriterEffect : MonoBehaviour
{
    [Header("Typing animation settings")]
    [SerializeField] private float CharactersPerSecond = 40f;

    private Coroutine typingCoroutine;
    private TMP_Text currentText;
    private Action OnComplete;

    public bool IsTyping { get; private set; }

    public void Play(TMP_Text targetText, string content, Action OnFinished = null)
    {
        StopPlaying();

        currentText = targetText;
        OnComplete = OnFinished;
        currentText.text = content ?? string.Empty;
        currentText.maxVisibleCharacters = 0;
        currentText.ForceMeshUpdate();

        int characterCount = currentText.textInfo.characterCount;

        if (characterCount == 0)
        {
            FinishTyping();
        }

        IsTyping = true;

        typingCoroutine = StartCoroutine(TypeText(characterCount));
    }

    private IEnumerator TypeText(int CharacterCount)
    {
        float visibleCharacters = 0f;


        while (visibleCharacters < CharacterCount)
        {
            yield return null;

            visibleCharacters+=Mathf.Max(1f,CharactersPerSecond)*Time.unscaledDeltaTime;
            currentText.maxVisibleCharacters = Mathf.FloorToInt(visibleCharacters);
        }

        FinishTyping();
    }

    public void Skip()
    {
        if(!IsTyping) return;
        if(typingCoroutine !=null) StopCoroutine(typingCoroutine);
        FinishTyping();
    }

    private void FinishTyping()
    {
        if (currentText != null)
        {
            currentText.maxVisibleCharacters = int.MaxValue;
        }   
        IsTyping = false;
        typingCoroutine = null;

        Action callback = OnComplete;
        OnComplete = null;
        callback?.Invoke();
        
    }
    public void StopPlaying()
    {
       if(typingCoroutine != null) StopCoroutine(typingCoroutine);
       typingCoroutine = null;
       IsTyping = false;
       OnComplete = null;
    }

    private void OnDisable()
    {
        StopPlaying();
    }
}

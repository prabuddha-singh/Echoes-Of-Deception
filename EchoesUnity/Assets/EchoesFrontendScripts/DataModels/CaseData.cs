using UnityEngine;
using System;

[Serializable] 
public class CaseData
{
    public string id;
    public string title;
    public string introduction;
    public string crime_scene_description;

    public VictimData victimData;

    public ClueData[] clues;
    public SuspectData[] suspects;
}

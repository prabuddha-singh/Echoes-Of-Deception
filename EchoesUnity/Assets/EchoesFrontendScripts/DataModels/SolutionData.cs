using System;

[Serializable]
public class SolutionData
{
    public string accused_id;
    public bool correct;
    public string culprit_id;
    public string explanation;
    public string[] evidence_ids;
    public string actual_sequence;
}
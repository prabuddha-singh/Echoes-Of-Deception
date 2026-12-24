using UnityEngine;
using System;


[Serializable]
public class LocalInvestigationData
{
    public string case_id;
    public AdditionalDetailsData additional_details;
    public JournalEntryData[] question_bank;
    public SolutionData solution;
}

using System.Collections;

using System.Collections.Generic;
using System.Diagnostics;
using UnityEngine;

using UnityEngine.UI;

using System.IO;

public class script : MonoBehaviour
{

    // XYZ Establishment
    //public Vector3 p;


    public Transform HapticCollider;

    public GameObject SpawnSphere;

    public Transform SpawnedSphere;

    public float XValue = 0;
    public float YValue = 0;
    public float ZValue = 0;
    public float TValue = 0;

    public float AChange = 0;
    public float angleChange = -1;

    public float Iter = 1;

    public Text XText; public Text YText; public Text ZText; public Text AText; public Text MText; public Text Itr; public Text NamedDisplay;

    // Mag/Ang text 
    //    Text Mag1Text;  Text Mag2Text;  Text Mag3Text;  Text Mag4Text;  Text MinMagText;
    //    Text Ang1Text;  Text Ang2Text;  Text Ang3Text;  Text Ang4Text;  Text MinAngText;

    //Magnitude and Angle 
    // float Mag1 = 0; float Mag2 = 0; float Mag3 = 0; float Mag4 = 0;
    // float Ang1 = 0; float Ang2 = 0; float Ang3 = 0; float Ang4 = 0;

    //Center of Circles
    //float X1 = -6.7f; float X2 = 1.8f; float X3 = 6.1f; float X4 = 10.4f;
    //float Y1 = -2f; float Y2 = -2f; float Y3 = -2f; float Y4 = -2f;


    float Yf = 0;

    //File Name

    public string NAME = "A";
    public string DATE = "B";
    public string FILENAME = "";

    public string FOLDERNAME = "";
    string ITERATION = "";
    public string ItrCheck = "";

    float rawCheck = 0;

    //var HapticCollider : GameObject;

    //.txt Checker
    float callCheck = 0;
    
    public float angCheck = 0;
    public float txtCheck = 0;
    public float txtUpdateSrt = 0; public float txtUpdateEnd = 0;
    public float rawtxtUpdateSrt = 0; public float rawtxtUpdateEnd = 0;
    // float rawcallCheck = 0;
    public float rawtxtCheck = 0;
    public float MagCheck = 0;

    public float timeValue = 0;
    float wait = 0;
    public float Spc = 0;

    public Transform small;
    public Transform big;
    float state = 0;

    //position Check
    float xCheck = 0;
    float yCheck = 0;
    float zCheck = 0;

    public Text timerText;

   

    // 1=big 2=small
    public float size = 1;

    float crcl = 0;
    

    // Start is called before the first frame update
    void Start()
    {
        string FILENAME = NAME + "_" + DATE; 
        string FOLDERNAME = NAME + "-" + DATE;
        string ITERATION = "1st";
        NamedDisplay.text = FILENAME;
        //folder creation
        Directory.CreateDirectory(Application.streamingAssetsPath + "/"+FOLDERNAME+"/");
        //Directory.CreateDirectory(Application.streamingAssetsPath + "/Raw_"+FOLDERNAME+"/");

        /*
        onetime = 0;

        txtCheck.text = 0;
        */

        //timer establishment
        timeValue = Time.deltaTime;

        //File Creating

        string txtDocumentName = Application.streamingAssetsPath + "/"+FOLDERNAME+"/" + FILENAME + ".txt";
        //string txtDocumentName = Application.streamingAssetsPath + "/Data_Logs/" + "PatBigCirc1"+ ".txt";

        /*if (!File.Exists(txtDocumentName))
        {
            File.WriteAllText(txtDocumentName, FILENAME + "\n");
            File.AppendAllText(txtDocumentName, "timer" + "\t" + "X" + "\t" + "Y" + "\t" + "Z" + "\t" + "A" + "\t" + "M" + "\n");
            txtCheck += 1;
        }*/

        string rawtxtDocumentName = Application.streamingAssetsPath + "/"+FOLDERNAME+"/" + FILENAME + "_raw0.txt";

        if (!File.Exists(rawtxtDocumentName))
        {
            File.WriteAllText(rawtxtDocumentName, FILENAME + "_raw\n");
            File.AppendAllText(rawtxtDocumentName, "timer" + "\t" + "X" + "\t" + "Y" + "\t" + "Z" + "\t" + "A" + "\t" + "M" + "\n");
            rawtxtCheck += 1;
        }



    }


    void Update()
    {
        

        //postion display value updater
        //XValue = p[0]= position.x;
        //YValue = p[1]= position.y;
        //ZValue = p[2]= position.z;

        float XValue = transform.position.x;
        float YValue = transform.position.y;
        float ZValue = transform.position.z;


        if (Input.GetKeyDown("space")) 
        {

            if (Spc == 1)
            {
                Spc = 2;
                UnityEngine.Debug.Log("Pausing Data");
            }
            else if (Spc == 2)
            {
                Spc = 1;
                UnityEngine.Debug.Log("Taking Data");
            }
            else
            {
                Spc = 1;
                UnityEngine.Debug.Log("Else'd");
            }
        }

        if (Input.GetKeyDown("h"))
        {
            //Swap Big for Small but not if data is being collected
            UnityEngine.Debug.Log("h key was pressed");
            if (Spc == 2 && size == 1)
            {
                UnityEngine.Debug.Log("Small Scene");
              //  Vector3 Small = transform.position();
                small.transform.position = new Vector3(4, 0, 100);
                big.transform.position = new Vector3(100, 0, 100);
                size = 2;
                crcl = 1;
                timeValue = 0;
                angleChange = 300;
                
            }
            else if (Spc == 2 && crcl == 1) 
            {
                crcl = 2;
                angleChange = 300;
            }
            else if (Spc == 2 && crcl == 2)
            {
                crcl = 3;
                angleChange = 300;
            }
            else if (Spc == 2 && crcl == 3)
            {
                small.transform.position = new Vector3(100, 0, 100);
                big.transform.position = new Vector3(0, 0, 100);
               
                angleChange = 300;
                Iter += 1; 
                size = 1; 
                state = 0; 
                crcl = 0;

            }
        }



            // I get the Y value of my object
            //var Xvalue:float = HapticCollider.transform.position.y;

            DisplayX(XValue);
            DisplayY(YValue);
            DisplayZ(ZValue);

        Itr.text = ITERATION;
        ItrCheck = ITERATION;

        //timer updater
        if (timeValue >= 0)

        {

            timeValue += Time.deltaTime;

        }


        MagnitudesAngles(XValue, YValue);


        DisplayTime(timeValue);


        CreateRawTextFile();


        //Angle Checking for Text File
        //AChange "000"


        if (AChange != angleChange)
        {
            if (Spc == 1)
            { 
                CreateTextFile();
                angleChange = AChange;
                callCheck += 1;
                //Instantiate(SpawnSphere);
                GameObject clone = Instantiate(SpawnSphere, new Vector3(transform.position.x, transform.position.y, 90), transform.rotation);
                clone.transform.SetParent(SpawnedSphere);

            }
          
        }
        else 
        {
            angCheck += 1;
        }


        /* if (rawCheck >= 4)
         {
             CreateTextFile();
             callCheck += 1;
             rawCheck = -1;
         }


         rawCheck += 1; 
        */


        //  MagnitudesAngles();



         


    }


    void DisplayX(float XToDisplay)

    {
        /*
        if (XToDisplay < 0)

        {

            XToDisplay = 0;

        }
        */

        xCheck += 1;

        float Xtransition = XToDisplay;

        if (size == 1)
        {

            state = 1;
            
        }
        else if (size == 2)
        {
            if (crcl == 1)
            {
                state = 2;
                Xtransition += 5;
            }
            else if (crcl == 2)
            {
                state = 3;
                Xtransition += 0;
            }
            else if (crcl == 3)
            {
                state = 4;
                Xtransition += -5;
            }
        }

                XText.text = string.Format("{0:00.0000}", Xtransition);

    }

    void DisplayY(float YToDisplay)

    {
        /*
        if (YToDisplay < 0)

        {

            YToDisplay = 0;

        }
        */

        yCheck += 1;

        float Ytransition = YToDisplay;


        if (Iter == 1)
        {
            ITERATION = "1st";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 3, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 3, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 3, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 3, 332);
                }
            }
        }
        else if (Iter == 2)
        {
            ITERATION = "2nd";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 103, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 103, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 103, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 103, 332);
                }
            }
        }
        else if (Iter == 3)
        {
            ITERATION = "3rd";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 203, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 203, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 203, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 203, 332);
                }
            }
        }
        else if (Iter == 4)
        {
            ITERATION = "4th";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 303, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 303, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 303, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 303, 332);
                }
            }
        }
        else if (Iter == 5)
        {
            ITERATION = "5th";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 403, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 403, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 403, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 403, 332);
                }
            }
        }
        else if (Iter == 6)
        {
            ITERATION = "6th";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 503, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 503, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 503, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 503, 332);
                }
            }
        }
        else if (Iter == 7)
        {
            ITERATION = "7th";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 603, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 603, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 6203, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 603, 332);
                }
            }
        }
        else if (Iter == 8)
        {
            ITERATION = "8th";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 703, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 703, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 703, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 703, 332);
                }
            }
        }
        else if (Iter == 9)
        {
            ITERATION = "9th";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 803, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 803, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 803, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 803, 332);
                }
            }
        }
        else if (Iter == 10)
        {
            ITERATION = "10th";
            if (size == 1)
            {

                SpawnedSphere.transform.position = new Vector3(7, 903, 32);

            }
            else if (size == 2)
            {
                if (crcl == 1)
                {
                    SpawnedSphere.transform.position = new Vector3(107, 903, 132);
                }
                else if (crcl == 2)
                {
                    SpawnedSphere.transform.position = new Vector3(207, 903, 232);
                }
                else if (crcl == 3)
                {
                    SpawnedSphere.transform.position = new Vector3(307, 903, 332);
                }
            }
        }
        else if (Iter == 10)
        {
            ITERATION = "Done";
        }


            YText.text = string.Format("{0:00.0000}", Ytransition);

    }

    void DisplayZ(float ZToDisplay)

    {
        /*
        if (ZToDisplay < 0)

        {

            ZToDisplay = 0;

        }
        */

        zCheck += 1;
        float Ztransition = ZToDisplay;

        if (size == 1)
        {

           
        }
        else if (size == 2)
        {
            if (crcl == 1)
            {
              
            }
            else if (crcl == 2)
            {
              
            }
            else if (crcl == 3)
            {
                
            }
        }

        ZText.text = string.Format("{0:00.0000}", Ztransition);

    }

    //timer function
    void DisplayTime(float timeToDisplay)

    {

        if (timeToDisplay < 0)

        {

            timeToDisplay = 0;

        }



        float minutes = Mathf.FloorToInt(timeToDisplay / 60);

        float seconds = Mathf.FloorToInt(timeToDisplay % 60);

        float milliseconds = timeToDisplay % 1 * 1000;



        timerText.text = string.Format("{0:00}:{1:00}:{2:000}", minutes, seconds, milliseconds);



    }


    void MagnitudesAngles(float relativex,float relativey)
    {
        //Vector3 relative = transform.InverseTransformPoint(transform.position);
        float relx = relativex;

        if (size == 1)
        {

            relx = relativex;

        }
        else if (size == 2)
        {
            if (crcl == 1)
            {
                relx = relativex +5;
            }
            else if (crcl == 2)
            {
                relx = relativex;
            }
            else if (crcl == 3)
            {
                relx = relativex - 5;
            }
        }

        float MagCurrent = Mathf.Sqrt(Mathf.Pow(relx, 2) + Mathf.Pow(relativey, 2));

        float AngleCurrent = Mathf.Atan2(relativey, relx) * Mathf.Rad2Deg;
        // if (size == 1)
        //{
        //     float MagCurrent = Mathf.Sqrt(Mathf.Pow(relativex, 2) + Mathf.Pow(relativey, 2));
        // }
        // else if (size == 2)
        // {
        //  float MagCurrent = Mathf.Sqrt(Mathf.Pow(relativex, 2) + Mathf.Pow(relativey, 2));
        // }

       AText.text = string.Format("{0:000.000}", AngleCurrent);
       MText.text = string.Format("{0:000.000}", MagCurrent);
       string Astring = string.Format("{0:000}", AngleCurrent);
        


       AChange = float.Parse(Astring);
    }





    //Text File Creater gets called within void Start()
    public void CreateTextFile()
    {
        txtUpdateSrt += 1;
        string FILENAME = NAME + "_" + DATE;
        string FOLDERNAME = NAME + "-" + DATE;

        if (size == 1)
        {
            string txtDocumentName = Application.streamingAssetsPath + "/"+FOLDERNAME+"/" + ITERATION + "_" + FILENAME + "_big0.txt";
            //string txtDocumentName = Application.streamingAssetsPath + "/Data_Logs/" + "PatBigCirc1"+ ".txt";

            if (!File.Exists(txtDocumentName))
            {
                File.WriteAllText(txtDocumentName, ITERATION + "_" + FILENAME + "\n");
                File.AppendAllText(txtDocumentName, "timer" + "\t" + "X" + "\t" + "Y" + "\t" + "Z" + "\t" + "A" + "\t" + "M" + "\n");
                txtCheck += 1;
            }


            // File.AppendAllText(txtDocumentName, "T = " + timerText.text + "\n" + "X = " + XText.text + "\n" + "Y = " + YText.text + "\n" + "Z = " + ZText.text + "\n");

            File.AppendAllText(txtDocumentName, timerText.text + "\t" + XText.text + "\t" + YText.text + "\t" + ZText.text + "\t" + AText.text + "\t" + MText.text);

            //    File.AppendAllText(txtDocumentName, MinMagText.text + "\t");
            //    File.AppendAllText(txtDocumentName, MinAngText.text + "\t");

            File.AppendAllText(txtDocumentName, "\n");
        }

        if (size ==2) {
            if (crcl == 1)
            {
                string txtDocumentName = Application.streamingAssetsPath + "/"+FOLDERNAME+"/" + ITERATION + "_" + FILENAME + "_small1.txt";
                //string txtDocumentName = Application.streamingAssetsPath + "/Data_Logs/" + "PatBigCirc1"+ ".txt";

                if (!File.Exists(txtDocumentName))
                {
                    File.WriteAllText(txtDocumentName, ITERATION + "_" + FILENAME + "\n");
                    File.AppendAllText(txtDocumentName, "timer" + "\t" + "X" + "\t" + "Y" + "\t" + "Z" + "\t" + "A" + "\t" + "M" + "\n");
                    txtCheck += 1;
                }


                // File.AppendAllText(txtDocumentName, "T = " + timerText.text + "\n" + "X = " + XText.text + "\n" + "Y = " + YText.text + "\n" + "Z = " + ZText.text + "\n");

                File.AppendAllText(txtDocumentName, timerText.text + "\t" + XText.text + "\t" + YText.text + "\t" + ZText.text + "\t" + AText.text + "\t" + MText.text);

                //    File.AppendAllText(txtDocumentName, MinMagText.text + "\t");
                //    File.AppendAllText(txtDocumentName, MinAngText.text + "\t");

                File.AppendAllText(txtDocumentName, "\n");
            }
            else if (crcl == 2)
            {
                string txtDocumentName = Application.streamingAssetsPath + "/"+FOLDERNAME+"/" + ITERATION + "_" + FILENAME + "_small2.txt";
                //string txtDocumentName = Application.streamingAssetsPath + "/Data_Logs/" + "PatBigCirc1"+ ".txt";

                if (!File.Exists(txtDocumentName))
                {
                    File.WriteAllText(txtDocumentName, ITERATION + "_" + FILENAME + "\n");
                    File.AppendAllText(txtDocumentName, "timer" + "\t" + "X" + "\t" + "Y" + "\t" + "Z" + "\t" + "A" + "\t" + "M" + "\n");
                    txtCheck += 1;
                }


                // File.AppendAllText(txtDocumentName, "T = " + timerText.text + "\n" + "X = " + XText.text + "\n" + "Y = " + YText.text + "\n" + "Z = " + ZText.text + "\n");

                File.AppendAllText(txtDocumentName, timerText.text + "\t" + XText.text + "\t" + YText.text + "\t" + ZText.text + "\t" + AText.text + "\t" + MText.text);

                //    File.AppendAllText(txtDocumentName, MinMagText.text + "\t");
                //    File.AppendAllText(txtDocumentName, MinAngText.text + "\t");

                File.AppendAllText(txtDocumentName, "\n");
            }
            else if (crcl == 3)
            {
                string txtDocumentName = Application.streamingAssetsPath + "/"+FOLDERNAME+"/" + ITERATION + "_" + FILENAME + "_small3.txt";
                //string txtDocumentName = Application.streamingAssetsPath + "/Data_Logs/" + "PatBigCirc1"+ ".txt";

                if (!File.Exists(txtDocumentName))
                {
                    File.WriteAllText(txtDocumentName, ITERATION + "_" + FILENAME + "\n");
                    File.AppendAllText(txtDocumentName, "timer" + "\t" + "X" + "\t" + "Y" + "\t" + "Z" + "\t" + "A" + "\t" + "M" + "\n");
                    txtCheck += 1;
                }


                // File.AppendAllText(txtDocumentName, "T = " + timerText.text + "\n" + "X = " + XText.text + "\n" + "Y = " + YText.text + "\n" + "Z = " + ZText.text + "\n");

                File.AppendAllText(txtDocumentName, timerText.text + "\t" + XText.text + "\t" + YText.text + "\t" + ZText.text + "\t" + AText.text + "\t" + MText.text);

                //    File.AppendAllText(txtDocumentName, MinMagText.text + "\t");
                //    File.AppendAllText(txtDocumentName, MinAngText.text + "\t");

                File.AppendAllText(txtDocumentName, "\n");
            }
        }

        

        txtUpdateEnd += 1;
        //File.AppendAllText(txtDocumentName,  timerText.text  + XText.text + YText.text +ZText.text + "\n");

    }

    public void CreateRawTextFile()
    {
        string FILENAME = NAME + "_" + DATE;
        string FOLDERNAME = NAME + "-" + DATE;
        rawtxtUpdateSrt += 1;
        string rawtxtDocumentName = Application.streamingAssetsPath + "/"+FOLDERNAME+"/" + ITERATION + "_" + FILENAME + "_raw0.txt";

        if (!File.Exists(rawtxtDocumentName))
        {
            File.WriteAllText(rawtxtDocumentName, ITERATION + "_" + FILENAME + "_raw\n \n");
            //File.AppendAllText(txtDocumentName, "timer     X     Y     Z "+ "\n");
            rawtxtCheck += 1;
        }

        File.AppendAllText(rawtxtDocumentName, timerText.text + "\t" + XText.text + "\t" + YText.text + "\t" + ZText.text + "\t" + AText.text + "\t" + MText.text);

      

        File.AppendAllText(rawtxtDocumentName, "\n");

        rawtxtUpdateEnd += 1;

    } 

}

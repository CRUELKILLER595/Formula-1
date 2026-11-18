const API =
"http://127.0.0.1:5000";

export async function getDrivers(){

const response =
await fetch(
`${API}/api/drivers`

);

return response.json();

}
export async function getDriver(id){
    const response=
    await fetch(
        `${API}/api/drivers/${id}`
    );
    return response.json();
}
export async function getTeams(){
const response=
await fetch(
`${API}/api/teams`
);
return response.json();
}
export async function getTeam(id){
const response=
await fetch(
`${API}/api/teams/${id}`
);
return response.json();
}
export async function getCircuits(){
const response=
await fetch(
`${API}/api/circuits`
);
return response.json();
}
export async function getCircuit(id){
const response=
await fetch(
`${API}/api/circuits/${id}`
);
return response.json();
}
export async function getSchedule(year){
const response=
await fetch(
`${API}/api/schedule/${year}`
);  
return response.json();
}
export async function GetDriverStandings(year){
const response=
await fetch(
`${API}/api/standings/drivers/${year}`
);
return response.json();
}
export async function GetTeamStandings(year){
const response=
await fetch(
`${API}/api/standings/constructors/${year}`
);
return response.json();
}
export async function getNews(){
const response=
await fetch(
`${API}/api/news`
);
return response.json();
}
export async function getArticle(id){
    const response=
await fetch(
`${API}/api/news/${id}`
);
return response.json();
}
export async function compareDrivers(driver1, driver2) {

    const response = await fetch(
        `http://127.0.0.1:5000/api/compare/drivers/${driver1}/${driver2}`
    );

    if (!response.ok) {
        throw new Error("Failed to compare drivers");
    }

    return await response.json();
}
export async function compareTeams(team1, team2) {

    const response = await fetch(
        `http://127.0.0.1:5000/api/compare/drivers/${team1}/${team2}`
    );

    if (!response.ok) {
        throw new Error("Failed to compare drivers");
    }

    return await response.json();
}





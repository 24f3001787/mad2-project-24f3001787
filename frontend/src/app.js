const { createApp } = Vue;
createApp({
data(){
return {
user:null,
message:"",
messageType:"success",
activeView:"home",
selectedRole:"",
loginForm:{email:"",password:""},
registerForm:{name:"",email:"",password:"",phone:""},
profileForm:{name:"",email:"",phone:""},
showProfileEdit:false,
trekForm:{name:"",description:"",location:"",difficulty:"Easy",duration_days:1,trek_date:"",max_participants:1,price:0},
staffForm:{name:"",email:"",password:"",phone:""},
filters:{search:"",location:"",difficulty:"",duration:""},
adminSearch:{treks:"",staff:"",users:""},
treks:[],
staff:[],
users:[],
bookings:[],
myBookings:[],
participants:[],
reports:{},
assignIds:{},
selectedTrek:null,
exportTaskId:null,
exportingBookings:false,
exportDownloadUrl:""
};
},
computed:{
isAdmin(){return this.user && this.user.role==="admin";},
isStaff(){return this.user && this.user.role==="staff";},
isTrekker(){return this.user && this.user.role==="trekker";},
filteredAdminTreks(){
const q=this.adminSearch.treks.toLowerCase().trim();
return this.treks.filter(t=>String(t.name||"").toLowerCase().includes(q)||String(t.location||"").toLowerCase().includes(q));
},
filteredAdminStaff(){
const q=this.adminSearch.staff.toLowerCase().trim();
return this.staff.filter(s=>String(s.name||"").toLowerCase().includes(q)||String(s.email||"").toLowerCase().includes(q));
},
filteredAdminUsers(){
const q=this.adminSearch.users.toLowerCase().trim();
return this.users.filter(u=>String(u.name||"").toLowerCase().includes(q)||String(u.email||"").toLowerCase().includes(q)||String(u.role||"").toLowerCase().includes(q));
}
},
async mounted(){
try{
const user=await this.api("/api/auth/me");
if(user&&user.id){
this.user=user;
this.activeView="dashboard";
await this.loadDashboard();
}
}catch(error){}
},
methods:{
async api(url,options={}){
const response=await fetch(url,{
...options,
credentials:"same-origin",
headers:{"Content-Type":"application/json",...(options.headers||{})}
});
const contentType=response.headers.get("content-type")||"";
let data;
if(contentType.includes("application/json")){
data=await response.json();
}else{
const responseText=await response.text();
data={message:responseText||"The server returned an unexpected response."};
}
if(!response.ok){
throw new Error(data.error||data.message||"Request failed.");
}
return data;
},
showMessage(message,type="success"){
this.message=message;
this.messageType=type;
},
async submitLogin(){
try{
const roleMap={"Admin":"admin","Trek Staff":"staff","Trekker":"trekker"};
const selectedRole=roleMap[this.selectedRole]||"";
const result=await this.api("/api/auth/login",{
method:"POST",
body:JSON.stringify({...this.loginForm,role:selectedRole})
});
this.user=result.user||result;
this.loginForm={email:"",password:""};
this.activeView="dashboard";
this.showMessage("Login successful.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async submitRegister(){
try{
await this.api("/api/auth/register",{
method:"POST",
body:JSON.stringify(this.registerForm)
});
this.selectedRole="Trekker";
this.loginForm={email:this.registerForm.email,password:""};
this.registerForm={name:"",email:"",password:"",phone:""};
this.activeView="login";
this.showMessage("Registration successful. Please log in.");
}catch(error){
this.showMessage(error.message,"danger");
}
},
async logout(){
try{
await this.api("/api/auth/logout",{method:"POST"});
}catch(error){}
this.user=null;
this.selectedRole="";
this.activeView="home";
this.treks=[];
this.staff=[];
this.users=[];
this.bookings=[];
this.myBookings=[];
this.participants=[];
this.reports={};
this.exportTaskId=null;
this.exportingBookings=false;
this.exportDownloadUrl="";
this.showProfileEdit=false;
this.showMessage("Logged out successfully.");
},
async loadDashboard(){
if(!this.user)return;
try{
if(this.user.role==="admin"){
const results=await Promise.all([
this.api("/api/admin/treks"),
this.api("/api/admin/staff"),
this.api("/api/admin/users"),
this.api("/api/admin/bookings")
]);
this.treks=results[0];
this.staff=results[1];
this.users=results[2];
this.bookings=results[3];
await this.loadReports();
}else if(this.user.role==="staff"){
this.treks=await this.api("/api/staff/treks");
}else if(this.user.role==="trekker"){
await this.filterTreks();
this.myBookings=await this.api("/api/trekker/bookings");
}
}catch(error){
this.showMessage(error.message,"danger");
}
},
async loadReports(){
try{
this.reports=await this.api("/api/admin/reports");
}catch(error){
this.showMessage("Could not load reports: "+error.message,"danger");
}
},
async addTrek(){
try{
await this.api("/api/admin/treks",{
method:"POST",
body:JSON.stringify(this.trekForm)
});
this.trekForm={name:"",description:"",location:"",difficulty:"Easy",duration_days:1,trek_date:"",max_participants:1,price:0};
this.showMessage("Trek added successfully.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async createStaff(){
try{
await this.api("/api/admin/staff",{
method:"POST",
body:JSON.stringify(this.staffForm)
});
this.staffForm={name:"",email:"",password:"",phone:""};
this.showMessage("Staff account created successfully.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async approveTrek(trek){
try{
await this.api("/api/admin/treks/"+trek.id,{
method:"PUT",
body:JSON.stringify({is_approved:true})
});
this.showMessage("Trek approved successfully.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async assignStaff(trek){
const staffId=Number(this.assignIds[trek.id]);
if(!Number.isInteger(staffId)||staffId<=0){
this.showMessage("Enter a valid Staff ID.","danger");
return;
}
try{
await this.api("/api/admin/treks/"+trek.id+"/assign/"+staffId,{method:"PUT"});
this.showMessage("Staff assigned successfully.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async updateUserStatus(user,field,value){
try{
const body={
is_active:field==="is_active"?value:user.is_active,
is_blacklisted:field==="is_blacklisted"?value:user.is_blacklisted
};
await this.api("/api/admin/users/"+user.id+"/status",{
method:"PUT",
body:JSON.stringify(body)
});
this.showMessage("User status updated.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async changeStatus(trek,status){
try{
await this.api("/api/staff/treks/"+trek.id+"/status",{
method:"PUT",
body:JSON.stringify({status})
});
this.showMessage("Trek status updated.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async updateSlots(trek){
try{
await this.api("/api/staff/treks/"+trek.id+"/slots",{
method:"PUT",
body:JSON.stringify({max_participants:Number(trek.max_participants)})
});
this.showMessage("Maximum participants updated successfully.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async loadParticipants(trek){
try{
this.selectedTrek=trek;
this.participants=await this.api("/api/staff/treks/"+trek.id+"/participants");
}catch(error){
this.showMessage(error.message,"danger");
}
},
async filterTreks(){
try{
const params=new URLSearchParams();
if(this.filters.search)params.append("search",this.filters.search);
if(this.filters.location)params.append("location",this.filters.location);
if(this.filters.difficulty)params.append("difficulty",this.filters.difficulty);
if(this.filters.duration)params.append("duration",this.filters.duration);
const query=params.toString();
this.treks=await this.api("/api/trekker/treks"+(query?"?"+query:""));
}catch(error){
this.showMessage(error.message,"danger");
}
},
async clearFilters(){
this.filters={search:"",location:"",difficulty:"",duration:""};
await this.filterTreks();
},
async bookTrek(trek){
try{
await this.api("/api/trekker/bookings",{
method:"POST",
body:JSON.stringify({trek_id:trek.id})
});
this.showMessage("Trek booked successfully.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
async cancelBooking(booking){
if(!confirm("Are you sure you want to cancel this booking?"))return;
try{
await this.api("/api/trekker/bookings/"+booking.id+"/cancel",{method:"PUT"});
this.showMessage("Booking cancelled successfully.");
await this.loadDashboard();
}catch(error){
this.showMessage(error.message,"danger");
}
},
openProfile(){
this.profileForm={
name:this.user.name||"",
email:this.user.email||"",
phone:this.user.phone||""
};
this.showProfileEdit=true;
},
async saveProfile(){
try{
const result=await this.api("/api/auth/me",{
method:"PUT",
body:JSON.stringify(this.profileForm)
});
this.user=result.user;
this.showProfileEdit=false;
this.showMessage("Profile updated successfully.");
}catch(error){
this.showMessage(error.message,"danger");
}
},
exportBookings(){
window.location.href="/api/admin/export";
},
async exportMyBookings(){
try{
this.exportingBookings=true;
this.exportDownloadUrl="";
const result=await this.api("/api/trekker/bookings/export",{method:"POST"});
this.exportTaskId=result.task_id;
this.showMessage("Export started. Preparing your booking history.");
this.checkBookingExport(result.task_id);
}catch(error){
this.exportingBookings=false;
this.showMessage(error.message,"danger");
}
},
async checkBookingExport(taskId){
try{
const result=await this.api("/api/trekker/bookings/export/"+taskId);
if(result.status==="SUCCESS"){
this.exportingBookings=false;
this.exportDownloadUrl=result.download_url;
this.showMessage("Your booking history is ready to download.");
}else if(result.status==="FAILURE"){
this.exportingBookings=false;
this.showMessage("Booking export failed. Please try again.","danger");
}else{
setTimeout(()=>{this.checkBookingExport(taskId);},2000);
}
}catch(error){
this.exportingBookings=false;
this.showMessage(error.message,"danger");
}
},
downloadMyBookings(){
if(this.exportDownloadUrl){
window.location.href=this.exportDownloadUrl;
}
},
openView(view){
this.activeView=view;
this.message="";
if(view==="login"){
this.loginForm={email:"",password:""};
}
if(view==="register"){
this.selectedRole="Trekker";
}
}
}
}).mount("#app");

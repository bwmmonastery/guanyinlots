# 

Source: https://firebase.google.com/docs/reference/js/v8
Fetched: 2026-10-25


# 

Firebase JavaScript SDK Reference

The Firebase JavaScript SDK implements the client-side libraries used by applications using Firebase services. This SDK is distributed via:

  * [CDN](/docs/web/setup#add-sdks-initialize)
  * [npm package](https://www.npmjs.com/package/firebase)

To get started using Firebase, see [Add Firebase to your JavaScript Project](https://firebase.google.com/docs/web/setup).

For source code, see the [Firebase JavaScript SDK Github repo](https://github.com/firebase/firebase-js-sdk).

API Reference [firebase](/docs/reference/js/v8/firebase)

  * [FirebaseError](/docs/reference/js/v8/firebase.FirebaseError)
  * [FirebaseIdToken](/docs/reference/js/v8/firebase.FirebaseIdToken)

[firebase.app](/docs/reference/js/v8/firebase.app)

  * [App](/docs/reference/js/v8/firebase.app.App)

[firebase.appcheck](/docs/reference/js/v8/firebase.appcheck)

  * [AppCheck](/docs/reference/js/v8/firebase.appcheck.AppCheck)
  * [AppCheckProvider](/docs/reference/js/v8/firebase.appcheck.AppCheckProvider)
  * [AppCheckToken](/docs/reference/js/v8/firebase.appcheck.AppCheckToken)
  * [AppCheckTokenResult](/docs/reference/js/v8/firebase.appcheck.AppCheckTokenResult)
  * [CustomProvider](/docs/reference/js/v8/firebase.appcheck.CustomProvider)
  * [CustomProviderOptions](/docs/reference/js/v8/firebase.appcheck.CustomProviderOptions)
  * [ReCaptchaEnterpriseProvider](/docs/reference/js/v8/firebase.appcheck.ReCaptchaEnterpriseProvider)
  * [ReCaptchaV3Provider](/docs/reference/js/v8/firebase.appcheck.ReCaptchaV3Provider)

[firebase.analytics](/docs/reference/js/v8/firebase.analytics)

  * [Analytics](/docs/reference/js/v8/firebase.analytics.Analytics)
  * [AnalyticsCallOptions](/docs/reference/js/v8/firebase.analytics.AnalyticsCallOptions)
  * [SettingsOptions](/docs/reference/js/v8/firebase.analytics.SettingsOptions)
  * [EventName](/docs/reference/js/v8/firebase.analytics.EventName)
  * [ControlParams](/docs/reference/js/v8/firebase.analytics.ControlParams)
  * [CustomParams](/docs/reference/js/v8/firebase.analytics.CustomParams)
  * [EventParams](/docs/reference/js/v8/firebase.analytics.EventParams)
  * [Item](/docs/reference/js/v8/firebase.analytics.Item)
  * [Promotion](/docs/reference/js/v8/firebase.analytics.Promotion)

[firebase.auth](/docs/reference/js/v8/firebase.auth)

  * [Auth](/docs/reference/js/v8/firebase.auth.Auth)
  * [ActionCodeInfo](/docs/reference/js/v8/firebase.auth.ActionCodeInfo)
  * [ActionCodeURL](/docs/reference/js/v8/firebase.auth.ActionCodeURL)
  * [ApplicationVerifier](/docs/reference/js/v8/firebase.auth.ApplicationVerifier)
  * [AuthCredential](/docs/reference/js/v8/firebase.auth.AuthCredential)
  * [AuthError](/docs/reference/js/v8/firebase.auth.AuthError)
  * [AuthProvider](/docs/reference/js/v8/firebase.auth.AuthProvider)
  * [AuthSettings](/docs/reference/js/v8/firebase.auth.AuthSettings)
  * [Config](/docs/reference/js/v8/firebase.auth.Config)
  * [ConfirmationResult](/docs/reference/js/v8/firebase.auth.ConfirmationResult)
  * [EmailAuthProvider](/docs/reference/js/v8/firebase.auth.EmailAuthProvider)
  * [EmulatorConfig](/docs/reference/js/v8/firebase.auth.EmulatorConfig)
  * [Error](/docs/reference/js/v8/firebase.auth.Error)
  * [FacebookAuthProvider](/docs/reference/js/v8/firebase.auth.FacebookAuthProvider)
  * [GithubAuthProvider](/docs/reference/js/v8/firebase.auth.GithubAuthProvider)
  * [GoogleAuthProvider](/docs/reference/js/v8/firebase.auth.GoogleAuthProvider)
  * [IdTokenResult](/docs/reference/js/v8/firebase.auth.IDTokenResult)
  * [MultiFactorAssertion](/docs/reference/js/v8/firebase.auth.MultiFactorAssertion)
  * [MultiFactorError](/docs/reference/js/v8/firebase.auth.MultiFactorError)
  * [MultiFactorInfo](/docs/reference/js/v8/firebase.auth.MultiFactorInfo)
  * [MultiFactorResolver](/docs/reference/js/v8/firebase.auth.MultiFactorResolver)
  * [MultiFactorSession](/docs/reference/js/v8/firebase.auth.MultiFactorSession)
  * [PhoneAuthCredential](/docs/reference/js/v8/firebase.auth.PhoneAuthCredential)
  * [PhoneMultiFactorAssertion](/docs/reference/js/v8/firebase.auth.PhoneMultiFactorAssertion)
  * [PhoneMultiFactorEnrollInfoOptions](/docs/reference/js/v8/firebase.auth.PhoneMultiFactorEnrollInfoOptions)
  * [PhoneMultiFactorGenerator](/docs/reference/js/v8/firebase.auth.PhoneMultiFactorGenerator)
  * [PhoneMultiFactorInfo](/docs/reference/js/v8/firebase.auth.PhoneMultiFactorInfo)
  * [PhoneMultiFactorSignInInfoOptions](/docs/reference/js/v8/firebase.auth.PhoneMultiFactorSignInInfoOptions)
  * [PhoneSingleFactorInfoOptions](/docs/reference/js/v8/firebase.auth.PhoneSingleFactorInfoOptions)
  * [MultiFactorUser](/docs/reference/js/v8/firebase.user.MultiFactorUser)
  * [OAuthCredential](/docs/reference/js/v8/firebase.auth.OAuthCredential)
  * [OAuthCredentialOptions](/docs/reference/js/v8/firebase.auth.OAuthCredentialOptions)
  * [OAuthProvider](/docs/reference/js/v8/firebase.auth.OAuthProvider)
  * [PhoneAuthProvider](/docs/reference/js/v8/firebase.auth.PhoneAuthProvider)
  * [RecaptchaVerifier](/docs/reference/js/v8/firebase.auth.RecaptchaVerifier)
  * [SAMLAuthProvider](/docs/reference/js/v8/firebase.auth.SAMLAuthProvider)
  * [TwitterAuthProvider](/docs/reference/js/v8/firebase.auth.TwitterAuthProvider)
  * [User](/docs/reference/js/v8/firebase.User)
  * [UserInfo](/docs/reference/js/v8/firebase.UserInfo)
  * [UserMetadata](/docs/reference/js/v8/firebase.auth.UserMetadata)

[firebase.database](/docs/reference/js/v8/firebase.database)

  * [DataSnapshot](/docs/reference/js/v8/firebase.database.DataSnapshot)
  * [Database](/docs/reference/js/v8/firebase.database.Database)
  * [OnDisconnect](/docs/reference/js/v8/firebase.database.OnDisconnect)
  * [Query](/docs/reference/js/v8/firebase.database.Query)
  * [Reference](/docs/reference/js/v8/firebase.database.Reference)
  * [ServerValue](/docs/reference/js/v8/firebase.database.ServerValue)
  * [ThenableReference](/docs/reference/js/v8/firebase.database.ThenableReference)
  * [TransactionResult](/docs/reference/js/v8/firebase.database.TransactionResult)

[firebase.firestore](/docs/reference/js/v8/firebase.firestore)

  * [Blob](/docs/reference/js/v8/firebase.firestore.Blob)
  * [CollectionReference](/docs/reference/js/v8/firebase.firestore.CollectionReference)
  * [DocumentChange](/docs/reference/js/v8/firebase.firestore.DocumentChange)
  * [DocumentReference](/docs/reference/js/v8/firebase.firestore.DocumentReference)
  * [DocumentSnapshot](/docs/reference/js/v8/firebase.firestore.DocumentSnapshot)
  * [FieldPath](/docs/reference/js/v8/firebase.firestore.FieldPath)
  * [FieldValue](/docs/reference/js/v8/firebase.firestore.FieldValue)
  * [Firestore](/docs/reference/js/v8/firebase.firestore.Firestore)
  * [FirestoreDataConverter](/docs/reference/js/v8/firebase.firestore.FirestoreDataConverter)
  * [FirestoreError](/docs/reference/js/v8/firebase.firestore.FirestoreError)
  * [GeoPoint](/docs/reference/js/v8/firebase.firestore.GeoPoint)
  * [GetOptions](/docs/reference/js/v8/firebase.firestore.GetOptions)
  * [LoadBundleTask](/docs/reference/js/v8/firebase.firestore.LoadBundleTask)
  * [LoadBundleTaskProgress](/docs/reference/js/v8/firebase.firestore.LoadBundleTaskProgress)
  * [PersistenceSettings](/docs/reference/js/v8/firebase.firestore.PersistenceSettings)
  * [Query](/docs/reference/js/v8/firebase.firestore.Query)
  * [QueryDocumentSnapshot](/docs/reference/js/v8/firebase.firestore.QueryDocumentSnapshot)
  * [QuerySnapshot](/docs/reference/js/v8/firebase.firestore.QuerySnapshot)
  * [SetOptions](/docs/reference/js/v8/firebase.firestore.SetOptions)
  * [Settings](/docs/reference/js/v8/firebase.firestore.Settings)
  * [SnapshotListenOptions](/docs/reference/js/v8/firebase.firestore.SnapshotListenOptions)
  * [SnapshotMetadata](/docs/reference/js/v8/firebase.firestore.SnapshotMetadata)
  * [SnapshotOptions](/docs/reference/js/v8/firebase.firestore.SnapshotOptions)
  * [Timestamp](/docs/reference/js/v8/firebase.firestore.Timestamp)
  * [Transaction](/docs/reference/js/v8/firebase.firestore.Transaction)
  * [WriteBatch](/docs/reference/js/v8/firebase.firestore.WriteBatch)

[firebase.functions](/docs/reference/js/v8/firebase.functions)

  * [Functions](/docs/reference/js/v8/firebase.functions.Functions)
  * [HttpsCallable](/docs/reference/js/v8/firebase.functions.HttpsCallable)
  * [HttpsCallableOptions](/docs/reference/js/v8/firebase.functions.HttpsCallableOptions)
  * [HttpsCallableResult](/docs/reference/js/v8/firebase.functions.HttpsCallableResult)
  * [HttpsError](/docs/reference/js/v8/firebase.functions.HttpsError)

[firebase.installations](/docs/reference/js/v8/firebase.installations)

  * [Installations](/docs/reference/js/v8/firebase.installations.Installations)

[firebase.messaging](/docs/reference/js/v8/firebase.messaging)

  * [Messaging](/docs/reference/js/v8/firebase.messaging.Messaging)
  * [FcmOptions](/docs/reference/js/v8/firebase.messaging.FcmOptions)
  * [MessagePayload](/docs/reference/js/v8/firebase.messaging.MessagePayload)
  * [NotificationPayload](/docs/reference/js/v8/firebase.messaging.NotificationPayload)

[firebase.performance](/docs/reference/js/v8/firebase.performance)

  * [Performance](/docs/reference/js/v8/firebase.performance.Performance)
  * [Trace](/docs/reference/js/v8/firebase.performance.Trace)

[firebase.remoteconfig](/docs/reference/js/v8/firebase.remoteconfig)

  * [RemoteConfig](/docs/reference/js/v8/firebase.remoteconfig.RemoteConfig)
  * [Settings](/docs/reference/js/v8/firebase.remoteconfig.Settings)
  * [Value](/docs/reference/js/v8/firebase.remoteconfig.Value)

[firebase.storage](/docs/reference/js/v8/firebase.storage)

  * [FirebaseStorageError](/docs/reference/js/v8/firebase.storage.FirebaseStorageError)
  * [FullMetadata](/docs/reference/js/v8/firebase.storage.FullMetadata)
  * [ListOptions](/docs/reference/js/v8/firebase.storage.ListOptions)
  * [ListResult](/docs/reference/js/v8/firebase.storage.ListResult)
  * [Reference](/docs/reference/js/v8/firebase.storage.Reference)
  * [SettableMetadata](/docs/reference/js/v8/firebase.storage.SettableMetadata)
  * [Storage](/docs/reference/js/v8/firebase.storage.Storage)
  * [StorageErrorCode](/docs/reference/js/v8/firebase.storage.StorageErrorCode)
  * [StorageObserver](/docs/reference/js/v8/firebase.storage.StorageObserver)
  * [UploadMetadata](/docs/reference/js/v8/firebase.storage.UploadMetadata)
  * [UploadTask](/docs/reference/js/v8/firebase.storage.UploadTask)
  * [UploadTaskSnapshot](/docs/reference/js/v8/firebase.storage.UploadTaskSnapshot)
